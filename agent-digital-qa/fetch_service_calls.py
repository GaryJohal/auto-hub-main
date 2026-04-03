"""
fetch_service_calls.py
----------------------
1. Authenticates with Microsoft Graph (Azure AD client credentials).
2. Lists all items inside the OneDrive "Recordings" folder.
3. Filters to items created/modified today and picks the FIRST one.
4. Downloads the file via @microsoft.graph.downloadUrl.
5. Uploads it to Azure Blob Storage (container: call-recordings).
6. Generates a SAS URL for the uploaded blob.
7. Submits the video to Azure Video Indexer via the SAS URL.
8. Saves item metadata + VI job info to data/service_call_today.json.

Usage:
    python fetch_service_calls.py

Reads credentials from .env in the same directory.
"""

import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


# ---------------------------------------------------------------------------
# Load .env
# ---------------------------------------------------------------------------

ENV_PATH = Path(__file__).parent / ".env"
if ENV_PATH.exists():
    for _line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _key, _, _val = _line.partition("=")
            os.environ.setdefault(_key.strip(), _val.strip())


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

# Azure AD (Microsoft Graph)
TENANT_ID     = os.environ["AZ_TENANT_ID"]
CLIENT_ID     = os.environ["AZ_CLIENT_ID"]
CLIENT_SECRET = os.environ["AZ_CLIENT_SECRET"]

GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# OneDrive source
ONEDRIVE_USER_ID = "3f79ace1-8cf8-4033-9432-3e4243b3c8c8"
ONEDRIVE_FOLDER  = "Recordings"

# Azure Blob Storage
STORAGE_ACCOUNT   = os.environ["AZURE_STORAGE_ACCOUNT"]
STORAGE_KEY       = os.environ["AZURE_STORAGE_KEY"]
STORAGE_CONTAINER = os.environ["AZURE_STORAGE_CONTAINER"]

# Azure Video Indexer
VI_API         = os.environ["VI_API"].rstrip("/")
VI_ACCOUNT_ID  = os.environ["AZURE_VI_ACCOUNT_ID"]
VI_LOCATION    = os.environ["AZURE_VI_LOCATION"]
VI_SUB_KEY     = os.environ["VI_SUBSCRIPTION_KEY"]
VI_CALLBACK    = os.environ["VI_CALLBACK_URL"]

# SAS token validity window (hours)
SAS_EXPIRY_HOURS = 2

OUTPUT_FILE = Path(__file__).parent / "data" / "service_call_today.json"
TODAY = date.today()


# ---------------------------------------------------------------------------
# HTTP helpers (stdlib)
# ---------------------------------------------------------------------------

def _http_post_form(url: str, fields: dict) -> dict:
    body = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode())


def _http_get_json(url: str, token: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def _http_get_bytes(url: str) -> bytes:
    """Download raw bytes from a pre-authenticated URL."""
    with urllib.request.urlopen(urllib.request.Request(url), timeout=120) as resp:
        return resp.read()


def _http_get_json_with_header(url: str, headers: dict) -> dict:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def _http_post_json_with_header(url: str, headers: dict) -> dict:
    req = urllib.request.Request(url, data=b"", headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


# ---------------------------------------------------------------------------
# Step 1 — Microsoft Graph Auth
# ---------------------------------------------------------------------------

def get_graph_token() -> str:
    token_url = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token"
    payload = {
        "grant_type":    "client_credentials",
        "client_id":     CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope":         "https://graph.microsoft.com/.default",
    }
    resp = _http_post_form(token_url, payload)
    token = resp.get("access_token")
    if not token:
        raise RuntimeError(f"Microsoft Graph auth failed: {resp}")
    print(f"[auth] Graph token obtained (expires_in={resp.get('expires_in')}s)")
    return token


# ---------------------------------------------------------------------------
# Step 2 — List OneDrive folder items
# ---------------------------------------------------------------------------

def fetch_all_items(token: str) -> list[dict]:
    url = (
        f"{GRAPH_BASE}/users/{ONEDRIVE_USER_ID}"
        f"/drive/root:/{ONEDRIVE_FOLDER}:/children"
    )
    all_items: list[dict] = []
    page = 1
    while url:
        print(f"[fetch] Page {page}: requesting children…")
        data = _http_get_json(url, token)
        batch: list[dict] = data.get("value") or []
        all_items.extend(batch)
        print(f"[fetch] Page {page}: {len(batch)} items (total: {len(all_items)})")
        url = data.get("@odata.nextLink")
        page += 1
    return all_items


# ---------------------------------------------------------------------------
# Step 3 — Filter to today, pick first
# ---------------------------------------------------------------------------

def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except (ValueError, AttributeError):
        return None


def pick_first_today(items: list[dict]) -> dict | None:
    for item in items:
        item_date = (
            _parse_date(item.get("createdDateTime"))
            or _parse_date(item.get("lastModifiedDateTime"))
        )
        if item_date == TODAY:
            return item
    return None


# ---------------------------------------------------------------------------
# Step 4 — Download file content
# ---------------------------------------------------------------------------

def download_file(item: dict) -> bytes:
    download_url = item.get("@microsoft.graph.downloadUrl")
    if not download_url:
        raise ValueError(
            f"Item '{item.get('name')}' has no @microsoft.graph.downloadUrl"
        )
    name = item.get("name", "unknown")
    size = item.get("size", "?")
    print(f"[download] Downloading '{name}' ({size} bytes)…")
    content = _http_get_bytes(download_url)
    print(f"[download] Downloaded {len(content)} bytes")
    return content


# ---------------------------------------------------------------------------
# Step 5 — Upload to Azure Blob Storage
# ---------------------------------------------------------------------------

def upload_to_blob(content: bytes, blob_name: str) -> str:
    """Upload bytes and return the blob URL (without SAS)."""
    try:
        from azure.storage.blob import BlobServiceClient
    except ImportError:
        raise RuntimeError(
            "azure-storage-blob is not installed. Run: pip install azure-storage-blob"
        )

    conn_str = (
        f"DefaultEndpointsProtocol=https;"
        f"AccountName={STORAGE_ACCOUNT};"
        f"AccountKey={STORAGE_KEY};"
        f"EndpointSuffix=core.windows.net"
    )
    print(f"[blob] Uploading '{blob_name}' to container '{STORAGE_CONTAINER}'…")
    service = BlobServiceClient.from_connection_string(conn_str)
    blob_client = service.get_blob_client(container=STORAGE_CONTAINER, blob=blob_name)
    blob_client.upload_blob(content, overwrite=True)
    print(f"[blob] Uploaded → {blob_client.url}")
    return blob_name  # return just the name; SAS built separately


# ---------------------------------------------------------------------------
# Step 6 — Generate SAS URL
# ---------------------------------------------------------------------------

def generate_sas_url(blob_name: str) -> str:
    """Generate a read-only SAS URL valid for SAS_EXPIRY_HOURS hours."""
    try:
        from azure.storage.blob import generate_blob_sas, BlobSasPermissions
    except ImportError:
        raise RuntimeError(
            "azure-storage-blob is not installed. Run: pip install azure-storage-blob"
        )

    expiry = datetime.now(timezone.utc) + timedelta(hours=SAS_EXPIRY_HOURS)
    sas_token = generate_blob_sas(
        account_name=STORAGE_ACCOUNT,
        container_name=STORAGE_CONTAINER,
        blob_name=blob_name,
        account_key=STORAGE_KEY,
        permission=BlobSasPermissions(read=True),
        expiry=expiry,
    )
    sas_url = (
        f"https://{STORAGE_ACCOUNT}.blob.core.windows.net"
        f"/{STORAGE_CONTAINER}/{urllib.parse.quote(blob_name)}?{sas_token}"
    )
    print(f"[sas] SAS URL generated (valid for {SAS_EXPIRY_HOURS}h)")
    return sas_url


# ---------------------------------------------------------------------------
# Step 7 — Upload to Azure Video Indexer
# ---------------------------------------------------------------------------

def get_vi_access_token() -> str:
    """Obtain a Video Indexer account-level access token."""
    url = (
        f"{VI_API}/auth/{VI_LOCATION}/Accounts/{VI_ACCOUNT_ID}"
        f"/AccessToken?allowEdit=true"
    )
    data = _http_get_json_with_header(url, {"Ocp-Apim-Subscription-Key": VI_SUB_KEY})
    # The response is a plain JSON string (the token itself), not a dict
    if isinstance(data, str):
        token = data.strip('"')
    else:
        token = data.get("accessToken") or data.get("access_token") or str(data)
    if not token:
        raise RuntimeError(f"Video Indexer auth failed: {data}")
    print("[vi] VI access token obtained")
    return token


def submit_to_video_indexer(sas_url: str, video_name: str) -> dict:
    """Submit the video URL to Azure Video Indexer and return the job response."""
    vi_token = get_vi_access_token()

    params = {
        "accessToken":   vi_token,
        "name":          video_name,
        "videoUrl":      sas_url,
        "callbackUrl":   VI_CALLBACK,
        "privacy":       "Private",
        "language":      "auto",
    }
    upload_url = (
        f"{VI_API}/{VI_LOCATION}/Accounts/{VI_ACCOUNT_ID}/Videos"
        f"?{urllib.parse.urlencode(params)}"
    )

    print(f"[vi] Submitting '{video_name}' to Video Indexer…")
    resp = _http_post_json_with_header(
        upload_url,
        headers={"Ocp-Apim-Subscription-Key": VI_SUB_KEY},
    )
    video_id = resp.get("id", "unknown")
    print(f"[vi] Submitted — Video Indexer ID: {video_id}")
    return resp


# ---------------------------------------------------------------------------
# Step 8 — Save metadata to JSON
# ---------------------------------------------------------------------------

def save_metadata(item: dict, blob_url: str, sas_url: str, vi_response: dict) -> None:
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetched_at":     datetime.now(timezone.utc).isoformat(),
        "date":           TODAY.isoformat(),
        "onedrive_user":  ONEDRIVE_USER_ID,
        "folder":         ONEDRIVE_FOLDER,
        "blob_url":       blob_url,
        "sas_url":        sas_url,
        "video_indexer":  vi_response,
        "item":           item,
    }
    OUTPUT_FILE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[save] Metadata saved → {OUTPUT_FILE}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print(f"=== Service Call fetch for {TODAY} ===")

    # Step 1 — Graph Auth
    try:
        token = get_graph_token()
    except Exception as e:
        print(f"[error] Graph auth failed: {e}")
        return

    # Step 2 — List items
    try:
        all_items = fetch_all_items(token)
    except Exception as e:
        print(f"[error] Failed to list OneDrive folder: {e}")
        return

    # Step 3 — Filter & pick first
    item = pick_first_today(all_items)
    if item is None:
        print(f"[info] No items found for today ({TODAY}). Nothing to process.")
        return
    print(f"[filter] Using item: '{item.get('name')}' (created: {item.get('createdDateTime')})")

    # Step 4 — Download
    try:
        content = download_file(item)
    except Exception as e:
        print(f"[error] Download failed: {e}")
        return

    # Step 5 — Upload to blob
    blob_name = item.get("name", f"service_call_{TODAY}.bin")
    try:
        upload_to_blob(content, blob_name)
        blob_url = (
            f"https://{STORAGE_ACCOUNT}.blob.core.windows.net"
            f"/{STORAGE_CONTAINER}/{urllib.parse.quote(blob_name)}"
        )
    except Exception as e:
        print(f"[error] Blob upload failed: {e}")
        return

    # Step 6 — Generate SAS URL
    try:
        sas_url = generate_sas_url(blob_name)
    except Exception as e:
        print(f"[error] SAS generation failed: {e}")
        return

    # Step 7 — Submit to Video Indexer
    video_name = Path(blob_name).stem  # filename without extension
    try:
        vi_response = submit_to_video_indexer(sas_url, video_name)
    except Exception as e:
        print(f"[error] Video Indexer submission failed: {e}")
        return

    # Step 8 — Save metadata
    try:
        save_metadata(item, blob_url, sas_url, vi_response)
    except Exception as e:
        print(f"[error] Failed to save metadata: {e}")
        return

    print("=== Done ===")


if __name__ == "__main__":
    main()
