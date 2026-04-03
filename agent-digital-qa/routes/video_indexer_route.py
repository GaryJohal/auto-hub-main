import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from process_recording import _get_video_indexer_token, audit_with_openai, slim_insights, append_insights

router = APIRouter(prefix="/api/videos")

AUDITS_DIR = Path(__file__).parent.parent / "data" / "recording_audits"
AUDITS_DIR.mkdir(parents=True, exist_ok=True)


def _fetch_video_insights(video_id: str) -> dict:
    vi_api = os.environ["VI_API"].rstrip("/")
    account_id = os.environ["AZURE_VI_ACCOUNT_ID"]
    location = os.environ["AZURE_VI_LOCATION"]

    access_token = _get_video_indexer_token()

    url = f"{vi_api}/{location}/Accounts/{account_id}/Videos/{video_id}/Index"
    params = {
        "accessToken": access_token,
        "includeSummarizedInsights": "true",
        "includeStreamingUrls": "false",
    }
    with httpx.Client(timeout=60) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
    return response.json()


def _process_callback(video_id: str):
    try:
        print(f"[vi-callback] Fetching insights for video {video_id} ...")
        index_response = _fetch_video_insights(video_id)

        # Slim and persist to insights.json before auditing
        slimmed = slim_insights(index_response)
        append_insights(slimmed)

        audit_result = audit_with_openai(slimmed, video_id)

        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = AUDITS_DIR / f"audit_{video_id}_{ts}.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(audit_result, f, indent=2, ensure_ascii=False)
        print(f"[vi-callback] Audit saved → {out}")

    except Exception as exc:
        print(f"[vi-callback] ERROR for video {video_id}: {exc}")


class TestInsightsPayload(BaseModel):
    videoId: str
    name: str = "test-recording"
    durationInSeconds: int = 0
    duration: str = "0:00:00"
    sourceLanguage: str = "en-US"
    transcript: list[Any] = []
    speakers: list[Any] = []
    sentiments: list[Any] = []
    emotions: list[Any] = []
    audioEffects: list[Any] = []
    keywords: list[Any] = []
    topics: list[Any] = []
    faces: list[Any] = []


@router.post("/test/save-insights")
async def test_save_insights(payload: TestInsightsPayload):
    """
    Test endpoint — POST a pre-slimmed insights object and verify it gets
    appended to insights.json without touching Azure Video Indexer.

    Postman: POST /api/videos/test/save-insights
    Body (raw JSON):
    {
      "videoId": "test-001",
      "name": "My Test Call",
      "transcript": [{"speakerId": 1, "text": "Hello there."}]
    }
    """
    slimmed = payload.model_dump()
    slimmed["receivedAt"] = datetime.now(timezone.utc).isoformat()
    append_insights(slimmed)
    return JSONResponse({"status": "saved", "videoId": payload.videoId})


@router.get("/events/video-indexer")
async def video_indexer_callback(
    background_tasks: BackgroundTasks,
    id: str = Query(...),
    state: str = Query(...),
    accountId: str = Query(None),
):
    """
    Azure Video Indexer calls this when processing completes:
        GET /api/videos/events/video-indexer?id=<videoId>&state=Processed
    Must return 200 immediately — audit runs in the background.
    """
    print(f"[vi-callback] id={id}  state={state}")

    if state != "Processed":
        return JSONResponse({"status": "acknowledged", "video_id": id, "state": state})

    background_tasks.add_task(_process_callback, id)
    return JSONResponse({"status": "accepted", "video_id": id})
