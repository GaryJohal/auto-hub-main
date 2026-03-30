"""
callback_server.py
------------------
FastAPI endpoint that receives Azure Video Indexer processing callbacks.

How Azure Video Indexer callbacks work
---------------------------------------
When you submit a video with a `callbackUrl`, Video Indexer makes a GET
request to that URL once indexing completes (or fails), appending these
query parameters:

  ?id=<videoId>&state=Processed&accountId=<accountId>

Your endpoint must:
  1. Respond with HTTP 200 immediately.
  2. Use the `id` to fetch the full insights from the Video Indexer API.
  3. Pass the insights to audit_with_openai() for QA scoring.

Run this server:
    uvicorn callback_server:app --host 0.0.0.0 --port 8001 --reload

The server must be publicly reachable. The project already uses Cloudflare
Tunnel (VI_CALLBACK_URL points to trycloudflare.com) — keep that tunnel
running while Video Indexer processes the video.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Query
from fastapi.responses import JSONResponse

from process_recording import _get_video_indexer_token, audit_with_openai

load_dotenv()

app = FastAPI(title="Recording Pipeline Callback Server")

AUDITS_DIR = Path(__file__).parent / "data" / "recording_audits"
AUDITS_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fetch_video_insights(video_id: str) -> dict:
    """
    Retrieve the full insights JSON for a processed video from Video Indexer.

    Required env vars:
        VI_API               — base API URL
        AZURE_VI_ACCOUNT_ID  — VI account GUID
        AZURE_VI_LOCATION    — Azure region (e.g. eastus)
    """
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


def _save_audit(audit_result: dict):
    """Persist the audit result as a JSON file keyed by video_id + timestamp."""
    video_id = audit_result.get("video_id", "unknown")
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = AUDITS_DIR / f"audit_{video_id}_{ts}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(audit_result, f, indent=2, ensure_ascii=False)
    print(f"[callback] Audit saved → {filename}")


# ---------------------------------------------------------------------------
# Background task
# ---------------------------------------------------------------------------

def process_callback_background(video_id: str):
    """
    Called in the background after we've already returned 200 to Video Indexer.
    Fetches insights and runs the OpenAI QA audit.
    """
    try:
        print(f"[callback] Fetching insights for video {video_id} ...")
        index_response = _fetch_video_insights(video_id)

        # Insights live under summarizedInsights or videos[0].insights
        insights = index_response.get("summarizedInsights") or (
            (index_response.get("videos") or [{}])[0].get("insights", {})
        )

        audit_result = audit_with_openai(insights, video_id)
        _save_audit(audit_result)

    except Exception as exc:
        # Log but don't crash — Video Indexer won't retry a 200 response
        print(f"[callback] ERROR processing video {video_id}: {exc}")


# ---------------------------------------------------------------------------
# Callback endpoint
# ---------------------------------------------------------------------------

@app.get("/api/videos/events/video-indexer")
async def video_indexer_callback(
    background_tasks: BackgroundTasks,
    id: str = Query(..., description="Video Indexer video ID"),
    state: str = Query(..., description="Processing state (Processed / Failed)"),
    accountId: str = Query(None, description="Video Indexer account ID"),
):
    """
    Receives the Video Indexer processing notification.

    Azure Video Indexer calls this endpoint as:
        GET /api/videos/events/video-indexer?id=<videoId>&state=Processed&accountId=<accountId>

    Path matches VI_CALLBACK_URL in .env (Cloudflare tunnel → this server).
    We must respond with 200 quickly, then fetch insights in the background.
    """
    print(f"[callback] Received — id={id}  state={state}")

    if state != "Processed":
        print(f"[callback] Video {id} ended with state '{state}' — skipping audit.")
        return JSONResponse(
            content={"status": "acknowledged", "video_id": id, "state": state}
        )

    # Offload the heavy work so we can return 200 immediately
    background_tasks.add_task(process_callback_background, id)

    return JSONResponse(
        content={
            "status": "accepted",
            "video_id": id,
            "message": "Audit queued in background",
        }
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok", "service": "recording-callback-server"}


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("callback_server:app", host="0.0.0.0", port=8001, reload=True)
