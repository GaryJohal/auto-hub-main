import asyncio
import os
import time
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

_TOKEN_LOCK = asyncio.Lock()
_TOKEN_CACHE: dict[str, Any] = {"access_token": None, "expires_at": 0.0}


async def _get_token(force: bool = False) -> str:
    auth_url = os.getenv("HALO_AUTH_URL", "")
    client_id = os.getenv("HALO_CLIENT_ID", "")
    client_secret = os.getenv("HALO_CLIENT_SECRET", "")
    tenant = os.getenv("HALOPSA_TENANT", "")

    if not all([auth_url, client_id, client_secret]):
        raise HTTPException(
            status_code=500,
            detail="HaloPSA credentials not configured. Check HALO_AUTH_URL, HALO_CLIENT_ID, HALO_CLIENT_SECRET in .env",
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


async def add_note_to_ticket(ticket_id: int, note: str) -> dict[str, Any]:
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        raise HTTPException(status_code=500, detail="HALO_RESOURCE_URL not configured in .env")

    token = await _get_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    
    payload = [
        {
            "ticket_id": ticket_id,
            "note": note,
            "outcome": "AI Notes"
        }
    ]

    url = f"{base_url}/Actions"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HaloPSA add note failed: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach HaloPSA API: {exc}") from exc

    data = r.json()
    return data[0] if isinstance(data, list) and data else data
