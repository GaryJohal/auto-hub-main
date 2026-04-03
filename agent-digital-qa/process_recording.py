"""
process_recording.py
--------------------
Orchestrates the full service-call recording pipeline:

  1. Read 365_servicecall_recordings.json → extract first recording
  2. Download the video file locally
  3. Upload to Azure Blob Storage → generate SAS URL
  4. Submit to Azure Video Indexer with a callback URL
  5. (Async) Receive insights via callback → audit with OpenAI

Run:
    python process_recording.py

Environment variables are loaded from .env (see .env.example).

Auth model: Azure Video Indexer uses ARM-based service principal auth
  (AZ_TENANT_ID / AZ_CLIENT_ID / AZ_CLIENT_SECRET) rather than a
  legacy subscription key.
"""

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from azure.core.credentials import AzureNamedKeyCredential
from azure.storage.blob import (
    BlobSasPermissions,
    BlobServiceClient,
    generate_blob_sas,
)
from dotenv import load_dotenv
from openai import OpenAI

# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

load_dotenv()

DATA_DIR = Path(__file__).parent / "data"
RECORDINGS_FILE = DATA_DIR / "365_servicecall_recordings.json"
QA_PARAMS_FILE = DATA_DIR / "servicecall_qa_parameters.json"
SCORES_FILE = DATA_DIR / "servicecall_score.json"
INSIGHTS_FILE = DATA_DIR / "insights.json"
AUDITS_FILE = DATA_DIR / "service_call_audits.json"
DOWNLOAD_DIR = Path(__file__).parent / "downloads"
DOWNLOAD_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Step 0 — Fetch fresh recordings from OneDrive Graph API
# ---------------------------------------------------------------------------

GRAPH_USER_ID = "3f79ace1-8cf8-4033-9432-3e4243b3c8c8"
GRAPH_RECORDINGS_URL = (
    f"https://graph.microsoft.com/v1.0/users/{GRAPH_USER_ID}"
    f"/drive/root:/Recordings:/children"
)


def _get_graph_token() -> str:
    """
    Obtain a Microsoft Graph bearer token.
    Uses GRAPH_CLIENT_ID / GRAPH_CLIENT_SECRET if set (recommended —
    a dedicated app registration with Files.Read.All on Graph).
    Falls back to AZ_CLIENT_ID / AZ_CLIENT_SECRET if not set.
    """
    tenant_id = os.environ["AZ_TENANT_ID"]
    client_id = os.getenv("GRAPH_CLIENT_ID") or os.environ["AZ_CLIENT_ID"]
    client_secret = os.getenv("GRAPH_CLIENT_SECRET") or os.environ["AZ_CLIENT_SECRET"]

    url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "https://graph.microsoft.com/.default",
    }
    with httpx.Client(timeout=30) as client:
        response = client.post(url, data=payload)
        response.raise_for_status()
    return response.json()["access_token"]


def fetch_recordings(filter_date: str = None) -> list[dict]:
    """
    Fetch ALL items from the OneDrive Recordings folder via Graph API,
    then filter in code to .mp4 files, optionally narrowed to a specific
    date (YYYY-MM-DD). Saves result to 365_servicecall_recordings.json.

    Uses fresh tempauth tokens so download URLs never expire before use.
    """
    print(f"[0] Fetching all recordings from OneDrive ...")
    token = _get_graph_token()
    headers = {"Authorization": f"Bearer {token}"}

    all_items = []
    url = GRAPH_RECORDINGS_URL

    # Page through all results (Graph returns max 200 per page)
    while url:
        with httpx.Client(timeout=30) as client:
            response = client.get(url, headers=headers)
            response.raise_for_status()
        data = response.json()
        all_items.extend(data.get("value", []))
        url = data.get("@odata.nextLink")

    print(f"    Total items fetched : {len(all_items)}")

    # Filter in code — only .mp4 files
    filtered = [i for i in all_items if i.get("name", "").endswith(".mp4")]

    # Optionally narrow to a specific date
    if filter_date:
        filtered = [i for i in filtered if i.get("createdDateTime", "").startswith(filter_date)]
        print(f"    After date filter ({filter_date}): {len(filtered)} recording(s)")
    else:
        print(f"    After .mp4 filter : {len(filtered)} recording(s)")

    for i, r in enumerate(filtered):
        print(f"      [{i}] {r.get('name')}  ({r.get('createdDateTime', '')[:10]})")

    payload = {"value": filtered}
    with open(RECORDINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"    Saved → {RECORDINGS_FILE}")

    return filtered


# ---------------------------------------------------------------------------
# Step 1 — Load recording metadata
# ---------------------------------------------------------------------------

def load_recording(index: int = 0, filter_date: str = None) -> dict:
    """
    Read 365_servicecall_recordings.json, optionally filter to a specific
    date (YYYY-MM-DD), then return the item at `index`.
    """
    with open(RECORDINGS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    recordings = data.get("value", [])
    if not recordings:
        raise ValueError("No recordings found in 365_servicecall_recordings.json")

    if filter_date:
        recordings = [
            r for r in recordings
            if r.get("createdDateTime", "").startswith(filter_date)
        ]
        if not recordings:
            raise ValueError(f"No recordings found for date {filter_date}")
        print(f"[1] {len(recordings)} recording(s) found for {filter_date}")

    if index >= len(recordings):
        raise ValueError(f"Index {index} out of range — only {len(recordings)} recording(s) available.")

    recording = recordings[index]
    download_url = recording.get("@microsoft.graph.downloadUrl")
    if not download_url:
        raise ValueError(f"Recording at index {index} has no @microsoft.graph.downloadUrl")

    print(f"[1] Recording [{index}]  : {recording.get('name')}")
    print(f"    Created          : {recording.get('createdDateTime')}")
    return recording


# ---------------------------------------------------------------------------
# Step 2 — Download video
# ---------------------------------------------------------------------------

def download_video(recording: dict) -> Path:
    """
    Stream-download the video from the Microsoft Graph download URL.
    Returns the local path of the saved file.
    """
    download_url: str = recording["@microsoft.graph.downloadUrl"]
    filename: str = recording.get("name", "recording.mp4")
    local_path = DOWNLOAD_DIR / filename

    if local_path.exists():
        print(f"[2] Video already downloaded: {local_path}")
        return local_path

    print(f"[2] Downloading video → {local_path} ...")
    with httpx.Client(follow_redirects=True, timeout=600) as client:
        with client.stream("GET", download_url) as response:
            response.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in response.iter_bytes(chunk_size=8 * 1024 * 1024):
                    f.write(chunk)

    size_mb = local_path.stat().st_size / (1024 * 1024)
    print(f"    Download complete — {size_mb:.1f} MB")
    return local_path


# ---------------------------------------------------------------------------
# Step 3 — Upload to Azure Blob Storage & generate SAS URL
# ---------------------------------------------------------------------------

def upload_to_blob(local_path: Path) -> str:
    """
    Upload the video to Azure Blob Storage and return a time-limited SAS URL.

    Uses chunked block-blob upload (16 MB blocks, 4 parallel connections) so
    that large recording files don't hit the default per-chunk socket timeout.

    Required env vars:
        AZURE_STORAGE_ACCOUNT    — storage account name  (e.g. qasg1)
        AZURE_STORAGE_KEY        — storage account key (base64)
        AZURE_STORAGE_CONTAINER  — target container     (e.g. call-recordings)
    Optional:
        AZURE_SAS_EXPIRY_HOURS   — SAS validity in hours (default: 4)
    """
    account_name = os.environ["AZURE_STORAGE_ACCOUNT"]
    account_key = os.environ["AZURE_STORAGE_KEY"]
    container_name = os.environ["AZURE_STORAGE_CONTAINER"]
    expiry_hours = int(os.getenv("AZURE_SAS_EXPIRY_HOURS", "4"))

    # Sanitise filename — spaces, &, and other special chars break SAS URLs
    # when the URL is passed as a query parameter to Video Indexer
    safe_filename = "".join(
        c if c.isalnum() or c in "-_." else "_" for c in local_path.name
    )
    blob_name = f"service-calls/{uuid.uuid4()}_{safe_filename}"
    file_size_mb = local_path.stat().st_size / (1024 * 1024)

    print(f"[3] Uploading {file_size_mb:.1f} MB → {container_name}/{blob_name} ...")

    credential = AzureNamedKeyCredential(account_name, account_key)

    # max_single_put_size and max_block_size are client-level config — they
    # must be passed to BlobServiceClient, not to upload_blob().
    # max_single_put_size=4MB forces block upload for all files (default is 64MB).
    # max_block_size=8MB keeps each chunk small so it finishes inside read_timeout.
    blob_service = BlobServiceClient(
        account_url=f"https://{account_name}.blob.core.windows.net",
        credential=credential,
        connection_timeout=30,
        read_timeout=600,
        max_single_put_size=4 * 1024 * 1024,
        max_block_size=8 * 1024 * 1024,
    )
    blob_client = blob_service.get_blob_client(container=container_name, blob=blob_name)

    with open(local_path, "rb") as data:
        blob_client.upload_blob(
            data,
            overwrite=True,
            max_concurrency=4,
        )

    print("    Upload complete. Generating SAS URL ...")

    sas_token = generate_blob_sas(
        account_name=account_name,
        container_name=container_name,
        blob_name=blob_name,
        account_key=account_key,
        permission=BlobSasPermissions(read=True),
        expiry=datetime.now(timezone.utc) + timedelta(hours=expiry_hours),
    )

    sas_url = (
        f"https://{account_name}.blob.core.windows.net"
        f"/{container_name}/{blob_name}?{sas_token}"
    )
    print(f"    SAS URL generated (expires in {expiry_hours}h)")
    return sas_url


# ---------------------------------------------------------------------------
# Step 4 — Azure Video Indexer — ARM-based auth + submission
# ---------------------------------------------------------------------------

def _get_arm_token() -> str:
    """
    Obtain an Azure Resource Manager bearer token using service principal
    client-credentials flow.

    Required env vars:
        AZ_TENANT_ID
        AZ_CLIENT_ID
        AZ_CLIENT_SECRET
    """
    tenant_id = os.environ["AZ_TENANT_ID"]
    client_id = os.environ["AZ_CLIENT_ID"]
    client_secret = os.environ["AZ_CLIENT_SECRET"]

    url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/token"
    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "resource": "https://management.azure.com/",
    }
    with httpx.Client(timeout=30) as client:
        response = client.post(url, data=payload)
        response.raise_for_status()
    return response.json()["access_token"]


def _get_video_indexer_token() -> str:
    """
    Exchange the ARM token for an Azure Video Indexer access token using the
    ARM generateAccessToken API (arm-based VI accounts only).

    Required env vars:
        AZ_SUBSCRIPTION_ID
        AZ_RESOURCE_GROUP
        AZ_VI_ACCOUNT_NAME   — the VI account resource name (e.g. QA-Video-indexer)
    """
    subscription_id = os.environ["AZ_SUBSCRIPTION_ID"]
    resource_group = os.environ["AZ_RESOURCE_GROUP"]
    account_name = os.environ["AZ_VI_ACCOUNT_NAME"]

    arm_token = _get_arm_token()

    url = (
        f"https://management.azure.com/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}"
        f"/providers/Microsoft.VideoIndexer/accounts/{account_name}"
        f"/generateAccessToken?api-version=2024-01-01"
    )
    headers = {"Authorization": f"Bearer {arm_token}"}
    body = {"permissionType": "Contributor", "scope": "Account"}

    with httpx.Client(timeout=30) as client:
        response = client.post(url, headers=headers, json=body)
        response.raise_for_status()

    return response.json()["accessToken"]


def submit_to_video_indexer(sas_url: str, video_name: str) -> dict:
    """
    Submit the video (via SAS URL) to Azure Video Indexer for indexing.
    Video Indexer will GET VI_CALLBACK_URL when processing is complete.

    Required env vars:
        VI_API               — base API URL (https://api.videoindexer.ai)
        AZURE_VI_ACCOUNT_ID  — VI account GUID
        AZURE_VI_LOCATION    — Azure region (e.g. eastus)
        VI_CALLBACK_URL      — public endpoint to receive completion events
    """
    vi_api = os.environ["VI_API"].rstrip("/")
    account_id = os.environ["AZURE_VI_ACCOUNT_ID"]
    location = os.environ["AZURE_VI_LOCATION"]
    callback_url = os.environ["VI_CALLBACK_URL"]

    print("[4] Obtaining Video Indexer access token (ARM) ...")
    access_token = _get_video_indexer_token()

    # Sanitise the video name — Video Indexer rejects most special characters
    safe_name = "".join(c if c.isalnum() or c in "-_. " else "_" for c in video_name)

    base_url = f"{vi_api}/{location}/Accounts/{account_id}/Videos"

    # Build the query string manually.
    # safe='%' prevents re-encoding already percent-encoded chars in the SAS URL
    # (e.g. the sig contains %2B — without safe='%' urlencode turns it into %252B).
    import urllib.parse
    params = {
        "accessToken": access_token,
        "name": safe_name,
        "videoUrl": sas_url,
        "language": "auto",
        "indexingPreset": "Default",
        "streamingPreset": "NoStreaming",
        "privacy": "Private",
    }
    # Only include callbackUrl if set — VI validates it at submission time,
    # so if the tunnel is unreachable the whole request will 400.
    if callback_url:
        params["callbackUrl"] = callback_url

    qs = urllib.parse.urlencode(
        params,
        quote_via=lambda s, safe, enc, err: urllib.parse.quote(s, safe="%"),
    )
    upload_url = f"{base_url}?{qs}"

    print(f"[4] Submitting to Video Indexer (callback → {callback_url}) ...")
    last_exc = None
    for attempt in range(1, 4):  # retry up to 3 times for transient DNS/network errors
        try:
            with httpx.Client(timeout=120) as client:
                response = client.post(upload_url)
                response.raise_for_status()
            break
        except (httpx.TransportError, httpx.TimeoutException) as exc:
            last_exc = exc
            print(f"    Attempt {attempt} failed ({exc}), retrying ...")
    else:
        raise last_exc

    result = response.json()
    print(f"    Submitted. Video Indexer ID : {result.get('id')}")
    print("    Processing runs asynchronously — insights delivered to callback URL.")
    return result


# ---------------------------------------------------------------------------
# Insights persistence — slim raw VI response and append to insights.json
# ---------------------------------------------------------------------------

def slim_insights(raw_index: dict) -> dict:
    """
    Extract only QA-relevant fields from a raw Video Indexer index response
    and return a clean dict.  Drops ocr, labels, shots, scenes, brands,
    framePatterns, blocks, namedLocations, namedPeople, textualContentModeration.
    """
    meta = raw_index  # top-level fields (id, name, durationInSeconds …)
    ins = (raw_index.get("videos") or [{}])[0].get("insights", {})

    def slim_inst(instances):
        return [
            {"start": i.get("adjustedStart"), "end": i.get("adjustedEnd")}
            for i in instances
        ]

    transcript = [
        {"speakerId": t["speakerId"], "text": t["text"]}
        for t in ins.get("transcript", [])
    ]
    keywords = [k["text"] for k in ins.get("keywords", [])]
    topics = [
        {"name": tp.get("name"), "referenceId": tp.get("referenceId")}
        for tp in ins.get("topics", [])
    ]
    faces = [
        {"id": fc.get("id"), "name": fc.get("name")}
        for fc in ins.get("faces", [])
    ]
    sentiments = [
        {
            "sentimentType": s.get("sentimentType"),
            "averageScore": s.get("averageScore"),
            "instances": slim_inst(s.get("instances", [])),
        }
        for s in ins.get("sentiments", [])
    ]
    emotions = [
        {"type": e.get("type"), "instances": slim_inst(e.get("instances", []))}
        for e in ins.get("emotions", [])
    ]
    speakers = [
        {"id": s.get("id"), "name": s.get("name"), "instanceCount": len(s.get("instances", []))}
        for s in ins.get("speakers", [])
    ]
    audio_effects = [
        {"type": ae.get("type"), "instanceCount": len(ae.get("instances", []))}
        for ae in ins.get("audioEffects", [])
    ]

    return {
        "videoId": meta.get("id"),
        "name": meta.get("name"),
        "durationInSeconds": meta.get("durationInSeconds"),
        "duration": ins.get("duration"),
        "sourceLanguage": ins.get("sourceLanguage"),
        "receivedAt": datetime.now(timezone.utc).isoformat(),
        "transcript": transcript,
        "speakers": speakers,
        "sentiments": sentiments,
        "emotions": emotions,
        "audioEffects": audio_effects,
        "keywords": keywords,
        "topics": topics,
        "faces": faces,
    }


def append_insights(slimmed: dict):
    """
    Append a slimmed insights object to insights.json.
    Creates the file with an empty array if it doesn't exist yet.
    Skips saving if the same videoId was already recorded.
    """
    if INSIGHTS_FILE.exists():
        with open(INSIGHTS_FILE, "r", encoding="utf-8") as f:
            existing: list = json.load(f)
    else:
        existing = []

    already_saved = {entry.get("videoId") for entry in existing}
    if slimmed.get("videoId") in already_saved:
        print(f"[insights] videoId {slimmed.get('videoId')} already in insights.json — skipping.")
        return

    existing.append(slimmed)

    with open(INSIGHTS_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)

    print(f"[insights] Saved entry #{len(existing)} to insights.json  (videoId={slimmed.get('videoId')})")


# ---------------------------------------------------------------------------
# Step 5 — OpenAI audit (invoked from callback_server after insights arrive)
# ---------------------------------------------------------------------------

_openai_client: OpenAI | None = None


def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _openai_client


def load_qa_parameters() -> dict:
    with open(QA_PARAMS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _build_audit_prompt(insights: dict, parameters: dict) -> str:
    """
    Build the OpenAI prompt from Video Indexer insights + QA parameters.

    Expects a pre-slimmed insights dict (as produced by insights.json after
    stripping ocr/labels/shots/scenes/brands/framePatterns etc.).  No
    additional trimming is needed — the caller passes only QA-relevant keys:
      transcript, speakers, sentiments, emotions, audioEffects,
      keywords, topics, faces, duration, sourceLanguage.
    """
    params_str = json.dumps(parameters["parameters"], indent=2)
    insights_str = json.dumps(insights, indent=2)

    return f"""You are a Quality Assurance analyst for an MSP called ITBD.
Audit the service call below using the QA parameters provided.

RULES:
- Score each parameter out of its maximum `score` value.
- If a parameter has `auto_fail: true` and the criterion is clearly violated,
  set "auto_fail_triggered": true and "score": 0.
- Base your evaluation ONLY on the insights data — do not invent information.
- Return ONLY a valid JSON object — no markdown fences, no explanation.

VIDEO INDEXER INSIGHTS:
{insights_str}

QA PARAMETERS:
{params_str}

Required output format:
{{
  "call_summary": "<3-5 sentence factual summary of what was discussed on the call: main topics, decisions made, overall tone>",

  "action_items": [
    {{
      "owner": "<speaker ID or name if identifiable, else 'Unknown'>",
      "action": "<specific task or follow-up committed to during the call>",
      "due_date_mentioned": "<exact date/timeframe mentioned, or null if none>"
    }}
  ],

  "scores": [
    {{
      "s_no": <int>,
      "parameter_code": "<string>",
      "parameter_name": "<string>",
      "score_awarded": <int>,
      "max_score": <int>,
      "auto_fail_triggered": <bool>,
      "notes": "<1-2 sentences of evidence drawn directly from the transcript or insights>"
    }}
  ],
  "total_score_awarded": <int>,
  "total_max_score": <int>,
  "percentage": <float>,
  "grade": "<Excellent|Good|Fair|Poor|Critical>",

  "strengths": [
    "<specific thing the agent did well, with a transcript reference>"
  ],

  "areas_of_improvement": [
    "<specific gap observed, tied to a QA parameter, with a transcript reference>"
  ],

  "opportunities": [
    "<upsell, process, or relationship opportunity spotted during the call>"
  ],

  "recommendations": [
    "<concrete, actionable coaching recommendation for the agent>"
  ],

  "sentiment_summary": {{
    "overall": "<Positive|Neutral|Negative>",
    "client_sentiment": "<Positive|Neutral|Negative — inferred from client-side transcript>",
    "notable_moments": [
      {{
        "timestamp": "<start time>",
        "observation": "<what happened — tone shift, tension, enthusiasm spike, etc.>"
      }}
    ]
  }}
}}"""


def audit_with_openai(insights: dict, video_id: str) -> dict:
    """
    Process Video Indexer insights with OpenAI against servicecall_qa_parameters.json.
    Returns the structured audit result dict.
    """
    parameters = load_qa_parameters()
    prompt = _build_audit_prompt(insights, parameters)

    print(f"[5] Auditing insights for video {video_id} with OpenAI ...")
    client = _get_openai_client()
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a senior QA analyst and coaching specialist for ITBD, an MSP. "
                    "You produce thorough, evidence-based call audits that help agents improve. "
                    "Always cite specific transcript moments in notes and observations. "
                    "Return only valid JSON — no markdown, no extra text."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    audit_result: dict = json.loads(response.choices[0].message.content)
    audit_result["video_id"] = video_id
    audit_result["call_name"] = insights.get("name", video_id)
    audit_result["audited_at"] = datetime.now(timezone.utc).isoformat()
    audit_result["audit_type"] = "service_call_recording"

    with open(SCORES_FILE, "w", encoding="utf-8") as f:
        json.dump(audit_result, f, indent=2, ensure_ascii=False)

    print(
        f"    Audit complete — {audit_result.get('percentage', '?')}% "
        f"({audit_result.get('grade', '?')})"
    )
    print(f"    Saved → {SCORES_FILE}")
    return audit_result


def append_audit(audit_result: dict):
    """
    Append a single audit result to audits.json.
    Skips if the same video_id was already audited.
    Creates the file with an empty array if it doesn't exist yet.
    """
    if AUDITS_FILE.exists() and AUDITS_FILE.stat().st_size > 0:
        with open(AUDITS_FILE, "r", encoding="utf-8") as f:
            existing: list = json.load(f)
    else:
        existing = []

    already_audited = {entry.get("video_id") for entry in existing}
    video_id = audit_result.get("video_id")
    if video_id in already_audited:
        print(f"[audits] video_id {video_id} already in audits.json — skipping.")
        return

    existing.append(audit_result)
    with open(AUDITS_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)
    print(f"[audits] Saved entry #{len(existing)} to audits.json  (video_id={video_id})")


def audit_batch_from_insights():
    """
    Process all entries in insights.json:
      1. Normalize each raw VI response with slim_insights()
      2. Audit with OpenAI against servicecall_qa_parameters.json
      3. Append each result to audits.json (skips already-audited video IDs)

    Usage:
        python process_recording.py --audit-batch
    """
    with open(INSIGHTS_FILE, "r", encoding="utf-8") as f:
        raw_entries: list = json.load(f)

    if not isinstance(raw_entries, list):
        raw_entries = [raw_entries]

    print(f"[batch] Found {len(raw_entries)} insight(s) in {INSIGHTS_FILE.name}")

    # Load existing audited IDs to skip already-done calls
    if AUDITS_FILE.exists() and AUDITS_FILE.stat().st_size > 0:
        with open(AUDITS_FILE, "r", encoding="utf-8") as f:
            existing_audits: list = json.load(f)
    else:
        existing_audits = []
    already_audited = {entry.get("video_id") for entry in existing_audits}

    for i, entry in enumerate(raw_entries):
        # Detect format: raw VI response has a "videos" key; slimmed has "transcript"
        if "videos" in entry:
            slimmed = slim_insights(entry)
        else:
            slimmed = entry  # already slimmed

        video_id = slimmed.get("videoId", f"entry_{i}")
        name = slimmed.get("name", video_id)

        if video_id in already_audited:
            print(f"[batch] [{i+1}/{len(raw_entries)}] SKIP (already audited): {name[:60]}")
            continue

        print(f"\n[batch] [{i+1}/{len(raw_entries)}] Auditing: {name[:60]}")
        try:
            audit_result = audit_with_openai(slimmed, video_id)
            append_audit(audit_result)
        except Exception as exc:
            print(f"[batch] ERROR auditing {video_id}: {exc}")

    print(f"\n[batch] Done. Results saved to {AUDITS_FILE}")


def audit_from_local_insights() -> dict:
    """
    Run the OpenAI audit directly from data/insights.json (already slimmed).
    Useful for testing without going through the full upload/VI pipeline.

    Usage:
        python process_recording.py --audit-only
    """
    insights_path = DATA_DIR / "insights.json"
    with open(insights_path, "r", encoding="utf-8") as f:
        insights = json.load(f)

    video_id = insights.get("videoId", "local")
    return audit_with_openai(insights, video_id)


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

def run_pipeline(index: int = None, filter_date: str = "2026-03-27"):
    """
    Execute steps 1-4 for recordings on `filter_date`.
    If `index` is given, process only that recording.
    If `index` is None, process ALL recordings for the date.
    Step 5 (audit) runs async via callback for each video.
    """
    print("=" * 60)
    print("Service Call Recording Pipeline")
    print("=" * 60)

    with open(RECORDINGS_FILE, "r", encoding="utf-8") as f:
        all_recordings = json.load(f).get("value", [])

    recordings = [
        r for r in all_recordings
        if r.get("createdDateTime", "").startswith(filter_date)
    ]

    if not recordings:
        raise ValueError(f"No recordings found for {filter_date} in {RECORDINGS_FILE}")

    if index is not None:
        if index >= len(recordings):
            raise ValueError(f"Index {index} out of range — only {len(recordings)} recording(s) for {filter_date}")
        recordings = [recordings[index]]

    print(f"Processing {len(recordings)} recording(s) for {filter_date}\n")

    results = []
    for i, recording in enumerate(recordings):
        print(f"--- [{i}] {recording.get('name')} ---")
        try:
            local_path = download_video(recording)
            sas_url = upload_to_blob(local_path)
            result = submit_to_video_indexer(sas_url, recording.get("name", "recording"))
            results.append({"name": recording.get("name"), "video_id": result.get("id"), "state": result.get("state")})
        except Exception as exc:
            print(f"    ERROR: {exc}")
            results.append({"name": recording.get("name"), "error": str(exc)})
        print()

    print("=" * 60)
    print(f"Done — {len([r for r in results if 'video_id' in r])}/{len(recordings)} submitted successfully.")
    for r in results:
        if "video_id" in r:
            print(f"  {r['name'][:60]}  →  {r['video_id']}")
        else:
            print(f"  {r['name'][:60]}  →  FAILED: {r['error']}")
    print(f"\nCallback URL : {os.environ.get('VI_CALLBACK_URL')}")
    print("=" * 60)

    return results


if __name__ == "__main__":
    import sys

    _index = None  # None = process all; set via --index=N to pick one
    _date = "2026-03-27"
    for _arg in sys.argv[1:]:
        if _arg.startswith("--index="):
            _index = int(_arg.split("=")[1])
        elif _arg.startswith("--date="):
            _date = _arg.split("=")[1]

    if "--audit-batch" in sys.argv:
        audit_batch_from_insights()
    elif "--audit-only" in sys.argv:
        audit_from_local_insights()
    else:
        run_pipeline(index=_index, filter_date=_date)
