import asyncio
import os
import re
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
import httpx
from pydantic import BaseModel, Field

from routes.haloPSA_route import DateWindow, inventory_count, priority_sla_tickets, team_wise_tickets
from routes.teamGPS_route import fetch_scorecard as fetch_teamgps_scorecard
from routes.teamGPS_route import fetch_csat as fetch_teamgps_csat
from services.qbr_deck.builder import OUTPUT_ROOT
from services.qbr_deck.mde_phase1_builder import build_mde_phase1_ppt
from services.gamma_service import (
    generate_gamma_prompt,
    submit_to_gamma,
    poll_gamma_generation,
    store_generation,
    get_gamma_api_key,
    _extract_pptx_url,
)

router = APIRouter()

GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"
SITE_SEARCH_URL = f"{GRAPH_BASE_URL}/sites"
SITE_SEARCH_TERM = "BHD"
LIST_DISPLAY_NAME = "Service Leaders"
QBR_UPLOAD_PARENT_PATH = "Service Calls/IMS"
QBR_UPLOAD_DECKS_FOLDER = "Decks"
DECK_TYPE_FOLDERS = {
    "QBR": "QBR",
    "MBR": "MBR",
    "WBR": "WBR & BiWBR",
}
DOWNLOADS_ROOT = Path(__file__).resolve().parents[1] / "downloads" / "sharepoint"
QUARTER_END_MONTHS = {
    "Q1": "Mar",
    "Q2": "Jun",
    "Q3": "Sep",
    "Q4": "Dec",
}

_SHAREPOINT_TOKEN_LOCK = asyncio.Lock()
_SHAREPOINT_TOKEN_CACHE: dict[str, Any] = {
    "access_token": None,
    "expires_at": 0.0,
}


class SharePointGenerateRequest(BaseModel):
    client_name: str = Field(..., min_length=1)
    deck_type: str = "QBR"
    year: int | None = Field(default=None, ge=2000, le=2100)
    quarter: str | None = None
    month: int | None = Field(default=None, ge=1, le=12)
    custom_start_date: str | None = None
    custom_end_date: str | None = None
    force_refresh_auth: bool = False
    patch_data_override: dict | None = None
    backup_insights_override: dict | None = None


def _get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise HTTPException(
            status_code=500,
            detail=f"Missing required environment variable: {name}",
        )
    return value


def _sanitize_path_component(value: str) -> str:
    sanitized = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    return sanitized.strip("-") or "default"


def _build_reports_folder_path(client_name: str, *, year: int, quarter: str) -> str:
    normalized_client_name = str(client_name or "").strip().strip("/")
    month_label = QUARTER_END_MONTHS.get(str(quarter).upper())
    if not month_label:
        raise HTTPException(status_code=400, detail=f"Unsupported quarter '{quarter}'")
    return f"Service Calls/IMS/{normalized_client_name}/Reports/{month_label}{year}"


def _build_monthly_reports_folder_path(client_name: str, *, year: int, month: int) -> str:
    normalized_client_name = str(client_name or "").strip().strip("/")
    month_label = date(year, month, 1).strftime("%b")
    return f"Service Calls/IMS/{normalized_client_name}/Reports/{month_label}{year}"


def _encode_graph_path(path: str) -> str:
    normalized = "/".join(segment for segment in path.split("/") if segment)
    return quote(normalized, safe="/-_.()")


def _normalize_rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        if isinstance(payload.get("report"), dict) and isinstance(payload["report"].get("rows"), list):
            return [row for row in payload["report"]["rows"] if isinstance(row, dict)]
        for key in ("data", "rows", "result", "results", "Results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
    return []


def _resolve_quarter_ranges(year: int, quarter: str) -> tuple[date, date, date, date]:
    quarter_number = int(quarter.replace("Q", ""))
    current_start_month = (quarter_number - 1) * 3 + 1
    current_start = date(year, current_start_month, 1)
    if quarter_number == 4:
        current_end = date(year + 1, 1, 1) - timedelta(days=1)
        previous_start = date(year, 7, 1)
        previous_end = date(year, 9, 30)
    else:
        current_end = date(year, current_start_month + 3, 1) - timedelta(days=1)
        if quarter_number == 1:
            previous_start = date(year - 1, 10, 1)
            previous_end = date(year - 1, 12, 31)
        else:
            previous_start_month = current_start_month - 3
            previous_start = date(year, previous_start_month, 1)
            previous_end = current_start - timedelta(days=1)
    return current_start, current_end, previous_start, previous_end


def _build_qbr_window(year: int, quarter: str) -> DateWindow:
    current_start, current_end, previous_start, previous_end = _resolve_quarter_ranges(year, quarter)
    current_end = min(current_end, date.today())
    return DateWindow(
        current_start=current_start,
        current_end_inclusive=current_end,
        current_end_exclusive=current_end + timedelta(days=1),
        previous_start=previous_start,
        previous_end_inclusive=previous_end,
        previous_end_exclusive=previous_end + timedelta(days=1),
        days=(current_end - current_start).days + 1,
    )


def _build_mbr_window(year: int, month: int) -> DateWindow:
    today = date.today()
    current_start = date(year, month, 1)
    if month == 12:
        next_month_start = date(year + 1, 1, 1)
    else:
        next_month_start = date(year, month + 1, 1)
    current_end = min(next_month_start - timedelta(days=1), today)

    if month == 1:
        previous_start = date(year - 1, 12, 1)
    else:
        previous_start = date(year, month - 1, 1)
    previous_end = current_start - timedelta(days=1)

    return DateWindow(
        current_start=current_start,
        current_end_inclusive=current_end,
        current_end_exclusive=current_end + timedelta(days=1),
        previous_start=previous_start,
        previous_end_inclusive=previous_end,
        previous_end_exclusive=previous_end + timedelta(days=1),
        days=(current_end - current_start).days + 1,
    )


def _build_custom_window(start: date, end: date) -> DateWindow:
    days = (end - start).days + 1
    previous_end = start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=days - 1)
    return DateWindow(
        current_start=start,
        current_end_inclusive=end,
        current_end_exclusive=end + timedelta(days=1),
        previous_start=previous_start,
        previous_end_inclusive=previous_end,
        previous_end_exclusive=previous_end + timedelta(days=1),
        days=days,
    )


def _normalize_deck_type(value: str | None) -> str:
    normalized = str(value or "QBR").strip().upper()
    if normalized not in DECK_TYPE_FOLDERS:
        raise HTTPException(status_code=400, detail="deck_type must be 'QBR', 'MBR', or 'WBR'")
    return normalized


def _validate_quarter(value: str | None) -> str:
    normalized = str(value or "").strip().upper()
    if normalized not in QUARTER_END_MONTHS:
        raise HTTPException(status_code=400, detail="quarter must be one of Q1, Q2, Q3, or Q4")
    return normalized


def _resolve_generation_period(body: SharePointGenerateRequest) -> dict[str, Any]:
    deck_type = _normalize_deck_type(body.deck_type)
    today = date.today()

    if deck_type == "WBR":
        if not body.custom_start_date or not body.custom_end_date:
            raise HTTPException(
                status_code=400,
                detail="custom_start_date and custom_end_date are required for WBR deck type",
            )
        try:
            wbr_start = date.fromisoformat(body.custom_start_date)
            wbr_end = date.fromisoformat(body.custom_end_date)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD") from exc
        if wbr_start > wbr_end:
            raise HTTPException(status_code=400, detail="custom_start_date must be on or before custom_end_date")
        if wbr_end > today:
            raise HTTPException(status_code=400, detail="custom_end_date cannot be in the future")
        normalized_client = str(body.client_name or "").strip().strip("/")
        return {
            "deck_type": deck_type,
            "quarter": None,
            "month": None,
            "review_title": "Weekly Business Review",
            "review_period_label": f"{body.custom_start_date} to {body.custom_end_date}",
            "period_slug": "wbr",
            "download_folder_key": f"wbr-{body.custom_start_date}-{body.custom_end_date}",
            "report_folder_path": f"Service Calls/IMS/{normalized_client}/Reports/WBR-{body.custom_start_date}",
            "window": _build_custom_window(wbr_start, wbr_end),
        }

    if body.year is None:
        raise HTTPException(status_code=400, detail="year is required for QBR and MBR deck types")

    if deck_type == "QBR":
        quarter = _validate_quarter(body.quarter)
        current_start, _, _, _ = _resolve_quarter_ranges(body.year, quarter)
        if current_start > today:
            raise HTTPException(
                status_code=400,
                detail=f"Selected QBR period {quarter} {body.year} is in the future",
            )
        return {
            "deck_type": deck_type,
            "quarter": quarter,
            "month": None,
            "review_title": "Quarterly Business Review",
            "review_period_label": f"{quarter} {body.year}",
            "period_slug": quarter.lower(),
            "download_folder_key": f"{body.year}-{quarter.lower()}",
            "report_folder_path": _build_reports_folder_path(
                body.client_name,
                year=body.year,
                quarter=quarter,
            ),
            "window": _build_qbr_window(body.year, quarter),
        }

    month = body.month
    if month is None:
        raise HTTPException(status_code=400, detail="month is required when deck_type is 'MBR'")

    current_start = date(body.year, month, 1)
    if current_start > today:
        month_label = current_start.strftime("%b %Y")
        raise HTTPException(
            status_code=400,
            detail=f"Selected MBR period {month_label} is in the future",
        )

    month_label = current_start.strftime("%b")
    return {
        "deck_type": deck_type,
        "quarter": None,
        "month": month,
        "review_title": "Monthly Business Review",
        "review_period_label": f"{month_label} {body.year}",
        "period_slug": month_label.lower(),
        "download_folder_key": f"{body.year}-m{month:02d}",
        "report_folder_path": _build_monthly_reports_folder_path(
            body.client_name,
            year=body.year,
            month=month,
        ),
        "window": _build_mbr_window(body.year, month),
    }


async def sharepoint_auth(force_refresh: bool = False) -> str:
    tenant_id = _get_required_env("SHAREPOINT_TENANT_ID")
    client_id = _get_required_env("SHAREPOINT_CLIENT_ID")
    client_secret = _get_required_env("SHAREPOINT_CLIENT_SECRET")
    scope = os.getenv("SHAREPOINT_SCOPE", "https://graph.microsoft.com/.default")
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"

    if not force_refresh:
        now = time.monotonic()
        async with _SHAREPOINT_TOKEN_LOCK:
            cached_token = _SHAREPOINT_TOKEN_CACHE.get("access_token")
            expires_at = float(_SHAREPOINT_TOKEN_CACHE.get("expires_at") or 0.0)
            if cached_token and expires_at > now:
                return str(cached_token)

    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": scope,
    }
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(token_url, data=payload, headers=headers)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "SharePoint auth failed",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach Microsoft Graph auth endpoint: {str(exc)}",
        ) from exc

    try:
        auth_response = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="SharePoint auth returned a non-JSON response",
        ) from exc

    access_token = auth_response.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=502,
            detail="SharePoint auth response is missing access_token",
        )

    expires_in = int(auth_response.get("expires_in") or 3600)
    safe_ttl = max(expires_in - 60, 60)
    async with _SHAREPOINT_TOKEN_LOCK:
        _SHAREPOINT_TOKEN_CACHE["access_token"] = access_token
        _SHAREPOINT_TOKEN_CACHE["expires_at"] = time.monotonic() + safe_ttl

    return str(access_token)


async def _graph_get(
    url: str,
    *,
    access_token: str,
    params: dict[str, Any] | None = None,
) -> Any:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers=headers, params=params)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "Microsoft Graph request returned an error",
                "url": str(exc.request.url),
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach Microsoft Graph: {str(exc)}",
        ) from exc

    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Microsoft Graph returned a non-JSON response",
        ) from exc


async def _graph_post(
    url: str,
    *,
    access_token: str,
    json_body: dict[str, Any],
) -> Any:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, headers=headers, json=json_body)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "Microsoft Graph POST request returned an error",
                "url": str(exc.request.url),
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach Microsoft Graph: {str(exc)}",
        ) from exc

    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Microsoft Graph returned a non-JSON response",
        ) from exc


async def _graph_put_bytes(
    url: str,
    *,
    access_token: str,
    content: bytes,
    content_type: str,
) -> Any:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "Content-Type": content_type,
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.put(url, headers=headers, content=content)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "Microsoft Graph PUT request returned an error",
                "url": str(exc.request.url),
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach Microsoft Graph: {str(exc)}",
        ) from exc

    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Microsoft Graph returned a non-JSON response",
        ) from exc


async def filter_sp_site(access_token: str) -> dict[str, Any]:
    payload = await _graph_get(
        SITE_SEARCH_URL,
        access_token=access_token,
        params={"search": SITE_SEARCH_TERM},
    )
    sites = payload.get("value") or []
    if not sites:
        raise HTTPException(
            status_code=404,
            detail=f"No SharePoint site found for search term '{SITE_SEARCH_TERM}'",
        )
    return sites[0]


async def filter_list(access_token: str, site_id: str) -> dict[str, Any]:
    url = f"{GRAPH_BASE_URL}/sites/{site_id}/lists"
    payload = await _graph_get(
        url,
        access_token=access_token,
        params={"$filter": f"displayName eq '{LIST_DISPLAY_NAME}'"},
    )
    lists = payload.get("value") or []
    if not lists:
        raise HTTPException(
            status_code=404,
            detail=f"No SharePoint list found with displayName '{LIST_DISPLAY_NAME}'",
        )
    return lists[0]


async def det_drive(access_token: str, site_id: str, list_id: str) -> dict[str, Any]:
    url = f"{GRAPH_BASE_URL}/sites/{site_id}/lists/{list_id}/drive"
    payload = await _graph_get(url, access_token=access_token)
    drive_id = payload.get("id")
    if not drive_id:
        raise HTTPException(
            status_code=502,
            detail="Drive response is missing id",
        )
    return payload


def _match_patch_report_name(file_name: str) -> bool:
    return str(file_name or "").strip().lower().endswith(".pdf")


def _match_backup_report_name(file_name: str) -> bool:
    return str(file_name or "").strip().lower().endswith(".xlsx")


async def list_report_folder(access_token: str, drive_id: str, *, folder_path: str) -> list[dict[str, Any]]:
    encoded_folder_path = _encode_graph_path(folder_path)
    url = f"{GRAPH_BASE_URL}/drives/{drive_id}/root:/{encoded_folder_path}:/children"
    try:
        payload = await _graph_get(url, access_token=access_token)
    except HTTPException as exc:
        if exc.status_code == 404:
            return []
        raise
    return list(payload.get("value") or [])


def _filter_downloadable_files(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    patch_item: dict[str, Any] | None = None
    backup_item: dict[str, Any] | None = None
    for item in items:
        if not item.get("file"):
            continue
        name = str(item.get("name") or "")
        if patch_item is None and _match_patch_report_name(name):
            patch_item = item
            continue
        if backup_item is None and _match_backup_report_name(name):
            backup_item = item

    selected: list[dict[str, Any]] = []
    if patch_item:
        selected.append(patch_item)
    if backup_item:
        selected.append(backup_item)
    return selected


def _find_downloaded_file(target_dir: Path, matcher) -> Path | None:
    for file_path in target_dir.iterdir() if target_dir.exists() else []:
        if file_path.is_file() and matcher(file_path.name):
            return file_path
    return None


async def _download_file_to_path(
    access_token: str,
    drive_id: str,
    item: dict[str, Any],
    destination_path: Path,
) -> None:
    download_url = item.get("@microsoft.graph.downloadUrl")
    item_id = item.get("id")

    headers = {}
    if download_url:
        request_url = str(download_url)
    else:
        if not item_id:
            raise HTTPException(
                status_code=502,
                detail=f"SharePoint item '{item.get('name', 'unknown')}' is missing id",
            )
        request_url = f"{GRAPH_BASE_URL}/drives/{drive_id}/items/{item_id}/content"
        headers["Authorization"] = f"Bearer {access_token}"

    try:
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
            response = await client.get(request_url, headers=headers)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "SharePoint file download returned an error",
                "file_name": item.get("name"),
                "url": request_url,
                "upstream": exc.response.text,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to download SharePoint file '{item.get('name')}': {str(exc)}",
        ) from exc

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    destination_path.write_bytes(response.content)


async def download_selected_reports(
    access_token: str,
    drive_id: str,
    items: list[dict[str, Any]],
    *,
    client_name: str,
    period_key: str,
) -> list[dict[str, Any]]:
    selected_items = _filter_downloadable_files(items)
    if not selected_items:
        return []

    target_dir = DOWNLOADS_ROOT / _sanitize_path_component(client_name) / period_key
    downloaded_files: list[dict[str, Any]] = []
    for item in selected_items:
        file_name = str(item.get("name") or "unknown")
        destination_path = target_dir / file_name
        await _download_file_to_path(access_token, drive_id, item, destination_path)
        downloaded_files.append(
            {
                "name": file_name,
                "saved_to": str(destination_path),
                "mime_type": item.get("file", {}).get("mimeType"),
                "size": item.get("size"),
                "id": item.get("id"),
            }
        )

    return downloaded_files


async def ensure_drive_folder(
    access_token: str,
    drive_id: str,
    *,
    parent_path: str,
    folder_name: str,
) -> dict[str, Any]:
    encoded_parent_path = _encode_graph_path(parent_path)
    children_url = f"{GRAPH_BASE_URL}/drives/{drive_id}/root:/{encoded_parent_path}:/children"
    existing_children = await _graph_get(children_url, access_token=access_token)
    for child in existing_children.get("value") or []:
        if child.get("folder") and str(child.get("name") or "") == folder_name:
            return child

    payload = await _graph_post(
        children_url,
        access_token=access_token,
        json_body={
            "name": folder_name,
            "folder": {},
            "@microsoft.graph.conflictBehavior": "rename",
        },
    )
    return payload


async def upload_generated_deck_to_sharepoint(
    access_token: str,
    drive_id: str,
    *,
    deck_type: str,
    client_name: str,
    deck_path: Path,
) -> dict[str, Any]:
    if not deck_path.exists() or not deck_path.is_file():
        raise HTTPException(status_code=500, detail="Generated deck file was not found for upload")

    target_folder = await ensure_drive_folder(
        access_token,
        drive_id,
        parent_path=QBR_UPLOAD_PARENT_PATH,
        folder_name=client_name,
    )
    target_folder_name = str(target_folder.get("name") or client_name)
    decks_folder = await ensure_drive_folder(
        access_token,
        drive_id,
        parent_path=f"{QBR_UPLOAD_PARENT_PATH}/{target_folder_name}",
        folder_name=QBR_UPLOAD_DECKS_FOLDER,
    )
    decks_folder_name = str(decks_folder.get("name") or QBR_UPLOAD_DECKS_FOLDER)
    deck_type_folder = await ensure_drive_folder(
        access_token,
        drive_id,
        parent_path=f"{QBR_UPLOAD_PARENT_PATH}/{target_folder_name}/{decks_folder_name}",
        folder_name=DECK_TYPE_FOLDERS[deck_type],
    )
    deck_type_folder_name = str(deck_type_folder.get("name") or DECK_TYPE_FOLDERS[deck_type])
    target_path = (
        f"{QBR_UPLOAD_PARENT_PATH}/{target_folder_name}/{decks_folder_name}/{deck_type_folder_name}/{deck_path.name}"
    )
    encoded_target_path = _encode_graph_path(target_path)
    upload_url = f"{GRAPH_BASE_URL}/drives/{drive_id}/root:/{encoded_target_path}:/content"
    uploaded_item = await _graph_put_bytes(
        upload_url,
        access_token=access_token,
        content=deck_path.read_bytes(),
        content_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )

    return {
        "folder_name": target_folder_name,
        "folder_id": target_folder.get("id"),
        "decks_folder_name": decks_folder_name,
        "decks_folder_id": decks_folder.get("id"),
        "deck_type_folder_name": deck_type_folder_name,
        "deck_type_folder_id": deck_type_folder.get("id"),
        "path": target_path,
        "item_id": uploaded_item.get("id"),
        "name": uploaded_item.get("name"),
        "size": uploaded_item.get("size"),
        "web_url": uploaded_item.get("webUrl"),
    }


async def _upload_gamma_pptx_to_sharepoint(
    generation_data: dict[str, Any],
    *,
    deck_type: str,
    client_name: str,
) -> None:
    """
    Called by the background poller when Gamma finishes.
    Downloads the PPTX from Gamma's export URL and uploads it to SharePoint.
    """
    pptx_url = _extract_pptx_url(generation_data)
    if not pptx_url:
        return  # No download URL available in the response

    try:
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            resp = await client.get(pptx_url)
        resp.raise_for_status()
        pptx_bytes = resp.content
    except Exception:
        return  # Non-fatal — generation data is still stored in the state dict

    # Re-authenticate and re-resolve drive for the upload
    try:
        sp_token = await sharepoint_auth()
        site = await filter_sp_site(sp_token)
        site_id = site.get("id")
        if not site_id:
            return
        sp_list = await filter_list(sp_token, site_id)
        list_id = sp_list.get("id")
        if not list_id:
            return
        drive = await det_drive(sp_token, site_id, list_id)
        drive_id = drive.get("id")
        if not drive_id:
            return
    except Exception:
        return

    # Write bytes to a temp path then upload
    tmp_path = Path("/tmp") / f"{_sanitize_path_component(client_name)}-gamma-deck.pptx"
    tmp_path.write_bytes(pptx_bytes)
    try:
        await upload_generated_deck_to_sharepoint(
            sp_token,
            drive_id,
            deck_type=deck_type,
            client_name=client_name,
            deck_path=tmp_path,
        )
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("/sharepoint/generate-qbr-assets")
async def generate_qbr_assets(body: SharePointGenerateRequest):
    period = _resolve_generation_period(body)
    report_window: DateWindow = period["window"]

    # --- SharePoint: authenticate, resolve drive, list report folder ---
    access_token = await sharepoint_auth(force_refresh=body.force_refresh_auth)
    site = await filter_sp_site(access_token)
    site_id = site.get("id")
    if not site_id:
        raise HTTPException(status_code=502, detail="Site response is missing id")

    sharepoint_list = await filter_list(access_token, site_id)
    list_id = sharepoint_list.get("id")
    if not list_id:
        raise HTTPException(status_code=502, detail="List response is missing id")

    drive = await det_drive(access_token, site_id, list_id)
    drive_id = drive.get("id")
    if not drive_id:
        raise HTTPException(status_code=502, detail="Drive response is missing id")

    report_folder_path = str(period["report_folder_path"])
    sharepoint_report_warnings: list[str] = []
    folder_items = await list_report_folder(access_token, drive_id, folder_path=report_folder_path)
    if not folder_items:
        sharepoint_report_warnings.append(
            f"No SharePoint report folder contents were found at '{report_folder_path}'. Continuing with Halo data only."
        )
    downloaded_files = await download_selected_reports(
        access_token,
        drive_id,
        folder_items,
        client_name=body.client_name,
        period_key=str(period["download_folder_key"]),
    )
    if folder_items and not downloaded_files:
        sharepoint_report_warnings.append(
            f"No matching patch PDF or backup XLSX files were found in '{report_folder_path}'. Continuing with Halo data only."
        )

    # --- Extract patch / backup data from downloaded files ---
    target_dir = DOWNLOADS_ROOT / _sanitize_path_component(body.client_name) / str(period["download_folder_key"])
    pdf_path = _find_downloaded_file(target_dir, _match_patch_report_name)
    excel_path = _find_downloaded_file(target_dir, _match_backup_report_name)

    from routes.data_extraction_route import do_extract_patch_management, do_extract_backup_report

    patch_data = None
    backup_insights = None

    if body.patch_data_override:
        patch_data = body.patch_data_override
    elif pdf_path and pdf_path.exists():
        try:
            patch_data = await do_extract_patch_management(pdf_path)
        except Exception as e:
            patch_data = {"error": str(e)}

    if body.backup_insights_override:
        backup_insights = body.backup_insights_override
    elif excel_path and excel_path.exists():
        try:
            backup_insights = await do_extract_backup_report(excel_path)
        except Exception as e:
            backup_insights = {"error": str(e)}

    # --- HaloPSA ticket data ---
    priority_payload, team_payload = await asyncio.gather(
        priority_sla_tickets(
            body.client_name,
            report_window,
            force_refresh_auth=body.force_refresh_auth,
            use_cache=True,
        ),
        team_wise_tickets(
            body.client_name,
            report_window,
            force_refresh_auth=body.force_refresh_auth,
            use_cache=True,
        ),
    )
    halo_warnings: list[str] = []
    inventory_payload: dict[str, Any] | None = None
    try:
        inventory_payload = await inventory_count(
            body.client_name,
            force_refresh_auth=body.force_refresh_auth,
            use_cache=True,
        )
    except HTTPException as exc:
        inventory_payload = {
            "client_name": body.client_name,
            "inventory_count": None,
            "error": exc.detail,
        }
        halo_warnings.append(
            f"Inventory count could not be resolved for '{body.client_name}'. Deck generation continued without a HaloPSA inventory total."
        )

    priority_rows = _normalize_rows(priority_payload)
    team_rows = _normalize_rows(team_payload)

    # --- Generate Gamma prompt via OpenAI ---
    data_payload = {
        "client_name": body.client_name,
        "deck_type": period["deck_type"],
        "review_title": period["review_title"],
        "review_period_label": period["review_period_label"],
        "current_range_label": f"{report_window.current_start.isoformat()} to {report_window.current_end_inclusive.isoformat()}",
        "previous_range_label": f"{report_window.previous_start.isoformat()} to {report_window.previous_end_inclusive.isoformat()}",
        "priority_rows": priority_rows,
        "team_rows": team_rows,
        "inventory_data": inventory_payload,
        "patch_data": patch_data,
        "backup_insights": backup_insights,
        "csat_reviews": [],
        "teamgps_records": [],
    }
    gamma_prompt = generate_gamma_prompt(data_payload)

    # --- Submit to Gamma and get generationId immediately ---
    gamma_api_key = get_gamma_api_key()
    generation_id = await submit_to_gamma(gamma_prompt, gamma_api_key)

    # Store generation state (deck_type and client_name needed for background upload)
    store_generation(
        generation_id,
        {
            "client_name": body.client_name,
            "review_period_label": period["review_period_label"],
            "deck_type": period["deck_type"],
            "source": "sharepoint",
        },
    )

    # Background task: poll Gamma every minute → on completion, upload PPTX to SharePoint
    deck_type_for_bg = str(period["deck_type"])
    client_name_for_bg = body.client_name

    async def _on_gamma_complete(generation_data: dict[str, Any]) -> None:
        await _upload_gamma_pptx_to_sharepoint(
            generation_data,
            deck_type=deck_type_for_bg,
            client_name=client_name_for_bg,
        )

    asyncio.create_task(poll_gamma_generation(generation_id, gamma_api_key, on_complete=_on_gamma_complete))

    return {
        "message": (
            "SharePoint reports downloaded and analyzed. "
            "Gamma deck generation started — the PPTX will be uploaded to SharePoint automatically when ready. "
            "Poll GET /gamma/generations/{generationId} for status."
        ),
        "generationId": generation_id,
        "status": "processing",
        "request": {
            "client_name": body.client_name,
            "deck_type": period["deck_type"],
            "year": body.year,
            "quarter": period["quarter"],
            "month": period["month"],
            "review_title": period["review_title"],
            "review_period_label": period["review_period_label"],
        },
        "site": {
            "id": site_id,
            "name": site.get("displayName") or site.get("name"),
            "web_url": site.get("webUrl"),
        },
        "drive": {
            "id": drive_id,
            "name": drive.get("name"),
            "web_url": drive.get("webUrl"),
        },
        "folder": {
            "path": report_folder_path,
            "item_count": len(folder_items),
        },
        "files": downloaded_files,
        "sharepoint_report_warnings": sharepoint_report_warnings,
        "patch_data": patch_data,
        "backup_insights": backup_insights,
        "halo_data": {
            "priority_rows": priority_rows,
            "team_rows": team_rows,
            "inventory_data": inventory_payload,
            "warnings": halo_warnings,
            "window": {
                "current_start": report_window.current_start.isoformat(),
                "current_end": report_window.current_end_inclusive.isoformat(),
                "previous_start": report_window.previous_start.isoformat(),
                "previous_end": report_window.previous_end_inclusive.isoformat(),
            },
        },
    }


@router.post("/mde/generate-deck")
async def generate_mde_deck(body: SharePointGenerateRequest):
    period = _resolve_generation_period(body)
    report_window: DateWindow = period["window"]
    requested_partner = str(body.client_name or "").strip()
    csat_reviews: list[dict[str, Any]] = []
    csat_error = ""
    teamgps_records: list[dict[str, Any]] = []
    teamgps_error = ""

    csat_result, teamgps_result = await asyncio.gather(
        fetch_teamgps_csat(
            page=1,
            fetch_all=True,
            from_submitted_date=report_window.current_start,
            to_submitted_date=report_window.current_end_inclusive,
        ),
        fetch_teamgps_scorecard(
            partner=requested_partner,
            start_date=report_window.current_start,
            end_date=report_window.current_end_inclusive,
        ),
        return_exceptions=True,
    )

    if isinstance(csat_result, HTTPException):
        csat_error = str(csat_result.detail)
    elif isinstance(csat_result, Exception):
        csat_error = str(csat_result)
    else:
        csat_payload = csat_result
        csat_reviews = list(((csat_payload or {}).get("data") or {}).get("results") or [])

    if isinstance(teamgps_result, HTTPException):
        teamgps_error = str(teamgps_result.detail)
    elif isinstance(teamgps_result, Exception):
        teamgps_error = str(teamgps_result)
    else:
        teamgps_payload = teamgps_result
        teamgps_records = list((((teamgps_payload or {}).get("data") or {}).get("data")) or [])

    deck = build_mde_phase1_ppt(
        {
            "client_name": body.client_name,
            "deck_type": period["deck_type"],
            "year": body.year,
            "quarter": period["quarter"],
            "month": period["month"],
            "period_slug": period["period_slug"],
            "review_period_label": period["review_period_label"],
            "csat_reviews": csat_reviews,
            "csat_scope_label": "All clients",
            "csat_error": csat_error,
            "teamgps_records": teamgps_records,
            "teamgps_error": teamgps_error,
        }
    )

    file_name = str(deck.get("file_name") or "mde-deck.pptx")
    headers = {
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(file_name)}",
        "X-Deck-File-Name": file_name,
        "Access-Control-Expose-Headers": "Content-Disposition, X-Deck-File-Name",
    }
    return Response(
        content=deck["content"],
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers=headers,
    )


@router.get("/sharepoint/qbr-decks/{deck_type}/{client_slug}/{file_name}")
async def download_qbr_deck(deck_type: str, client_slug: str, file_name: str):
    safe_deck_type = _normalize_deck_type(deck_type).lower()
    safe_client_slug = _sanitize_path_component(client_slug)
    safe_file_name = Path(file_name).name
    file_path = (OUTPUT_ROOT / safe_deck_type / safe_client_slug / safe_file_name).resolve()
    output_root = OUTPUT_ROOT.resolve()

    if output_root not in file_path.parents:
        raise HTTPException(status_code=400, detail="Invalid deck path")

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Deck not found")

    return FileResponse(
        path=file_path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=safe_file_name,
    )


@router.get("/sharepoint/qbr-decks/{client_slug}/{file_name}")
async def download_legacy_qbr_deck(client_slug: str, file_name: str):
    safe_client_slug = _sanitize_path_component(client_slug)
    safe_file_name = Path(file_name).name
    output_root = OUTPUT_ROOT.resolve()

    for deck_type in ("qbr", "mbr"):
        file_path = (OUTPUT_ROOT / deck_type / safe_client_slug / safe_file_name).resolve()
        if output_root not in file_path.parents:
            continue
        if file_path.exists() and file_path.is_file():
            return FileResponse(
                path=file_path,
                media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                filename=safe_file_name,
            )

    raise HTTPException(status_code=404, detail="Deck not found")
