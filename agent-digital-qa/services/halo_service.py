"""
halo_service.py
---------------
Async HaloPSA authentication and ticket creation for agent-digital-qa.
Credentials are read from environment variables (loaded via .env at startup).

Environment variables required:
  HALOPSA_AUTH_URL        - e.g. https://itbd.halopsa.com/auth/token
  HALOPSA_CLIENT_ID
  HALOPSA_CLIENT_SECRET
  HALO_RESOURCE_URL       - e.g. https://itbd.halopsa.com/api
  HALOPSA_TENANT          - (optional) tenant slug

Optional QA-specific settings:
  HALOPSA_QA_TICKETTYPE_ID  - ticket type for QA alerts (default: 1)
  HALOPSA_QA_TEAM           - team name for QA alerts (default: "Service Management")
"""

import asyncio
import os
import time
from typing import Any

import httpx
from fastapi import HTTPException

_TOKEN_LOCK = asyncio.Lock()
_TOKEN_CACHE: dict[str, Any] = {"access_token": None, "expires_at": 0.0}


async def _get_token(force: bool = False) -> str:
    auth_url = os.getenv("HALOPSA_AUTH_URL", "")
    client_id = os.getenv("HALOPSA_CLIENT_ID", "")
    client_secret = os.getenv("HALOPSA_CLIENT_SECRET", "")
    tenant = os.getenv("HALOPSA_TENANT", "")

    if not all([auth_url, client_id, client_secret]):
        raise HTTPException(
            status_code=500,
            detail="HaloPSA credentials not configured. Check HALOPSA_AUTH_URL, HALOPSA_CLIENT_ID, HALOPSA_CLIENT_SECRET in .env",
        )

    if not force:
        now = time.monotonic()
        async with _TOKEN_LOCK:
            token = _TOKEN_CACHE.get("access_token")
            expires = float(_TOKEN_CACHE.get("expires_at") or 0.0)
            if token and expires > now:
                return str(token)

    payload: dict[str, str] = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "all",
    }
    if tenant:
        payload["tenant"] = tenant

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(
                auth_url,
                data=payload,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HaloPSA auth failed: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach HaloPSA auth endpoint: {exc}") from exc

    data = r.json()
    access_token = data.get("access_token")
    if not access_token:
        raise HTTPException(status_code=502, detail="HaloPSA auth response missing access_token")

    expires_in = int(data.get("expires_in") or 3600)
    async with _TOKEN_LOCK:
        _TOKEN_CACHE["access_token"] = access_token
        _TOKEN_CACHE["expires_at"] = time.monotonic() + max(expires_in - 30, 30)

    return str(access_token)


async def create_halo_ticket(summary: str, details: str, priority_id: int = 3) -> dict[str, Any]:
    """
    Create a ticket on the HaloPSA Service Management board.
    Returns the created ticket dict from HaloPSA (includes 'id' and 'ref').
    """
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    team = os.getenv("HALOPSA_QA_TEAM", "Operational Training")
    ticket_type_id = int(os.getenv("HALOPSA_QA_TICKETTYPE_ID", "150"))

    if not base_url:
        raise HTTPException(status_code=500, detail="HALO_RESOURCE_URL not configured in .env")

    token = await _get_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    # HaloPSA ticket creation expects an array payload
    payload = [
        {
            "summary": summary,
            "details": details,
            "tickettype_id": ticket_type_id,
            "team": team,
            "priority_id": priority_id,
        }
    ]

    url = f"{base_url}/Tickets"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HaloPSA ticket creation failed: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach HaloPSA API: {exc}") from exc

    data = r.json()
    # HaloPSA returns an array of created tickets
    return data[0] if isinstance(data, list) and data else data


async def fetch_halo_ticket(ticket_id: int | str) -> dict[str, Any]:
    """
    Fetch a single ticket from HaloPSA by ID.
    GET {HALO_RESOURCE_URL}/Tickets/{ticket_id}
    """
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        raise HTTPException(status_code=500, detail="HALO_RESOURCE_URL not configured in .env")

    token = await _get_token()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    url = f"{base_url}/Tickets/{ticket_id}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(url, headers=headers)
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HaloPSA fetch ticket failed: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach HaloPSA API: {exc}") from exc

    return r.json()


async def fetch_halo_ticket_actions(ticket_id: int | str) -> list[dict[str, Any]]:
    """
    Fetch all actions (notes) for a ticket from HaloPSA.
    GET {HALO_RESOURCE_URL}/Actions?ticket_id={ticket_id}
    """
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        raise HTTPException(status_code=500, detail="HALO_RESOURCE_URL not configured in .env")

    token = await _get_token()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    url = f"{base_url}/Actions"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(url, headers=headers, params={"ticket_id": ticket_id})
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HaloPSA fetch actions failed: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach HaloPSA API: {exc}") from exc

    data = r.json()
    # HaloPSA typically wraps results in an array or {"actions": [...]}
    if isinstance(data, list):
        return data
    return data.get("actions", data.get("items", []))


async def fetch_halo_ticket_time_entries(ticket_id: int | str) -> list[dict[str, Any]]:
    """
    Fetch total time logged on a ticket via HaloPSA's SQL Report endpoint.

    Uses a SUM(Actions.TimeTaken) query so we get the aggregated hours regardless
    of whether technicians log time inline on notes or via the dedicated timer.

    Returns a single-element list shaped like [{"timetaken": <float_hours>}] so
    _calculate_time_spent_minutes can consume it without changes.
    Falls back to an empty list on any error.
    """
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        return []

    sql = f"""
        SELECT
            F.Faultid,
            SUM(A.TimeTaken) AS TotalTimeTaken
        FROM Faults F
        LEFT JOIN actions A
            ON F.faultid = A.Faultid
        WHERE F.Faultid = '{int(ticket_id)}'
        GROUP BY F.Faultid
    """

    payload = [{"_loadreportonly": True, "sql": sql}]
    report_url = f"{base_url}/Report"

    try:
        token = await _get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            r = await client.post(report_url, headers=headers, json=payload)
        r.raise_for_status()

        data = r.json()
        rows = data.get("report", {}).get("rows", [])
        if not rows:
            return []

        total_hours = float(rows[0].get("TotalTimeTaken") or 0)
        return [{"timetaken": total_hours}]

    except Exception:
        return []


async def delete_halo_ticket(ticket_id: int) -> bool:
    """
    Delete a ticket from HaloPSA by ID.
    Returns True if deleted, False if ticket was not found (404).
    """
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        raise HTTPException(status_code=500, detail="HALO_RESOURCE_URL not configured in .env")

    token = await _get_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    url = f"{base_url}/Tickets/{ticket_id}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.delete(url, headers=headers)
        if r.status_code == 404:
            return False
        r.raise_for_status()
        return True
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return False
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HaloPSA ticket deletion failed: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach HaloPSA API: {exc}") from exc
