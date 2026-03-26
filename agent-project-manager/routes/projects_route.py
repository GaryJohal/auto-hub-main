import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException

router = APIRouter()

# ---------------------------------------------------------------------------
# Token cache
# ---------------------------------------------------------------------------

_HALO_TOKEN_LOCK = asyncio.Lock()
_HALO_TOKEN_CACHE: dict[str, Any] = {
    "access_token": None,
    "expires_at": 0.0,
}

# ---------------------------------------------------------------------------
# Projects cache — no TTL, lives until an explicit refresh is requested
# ---------------------------------------------------------------------------

_PROJECTS_CACHE_LOCK = asyncio.Lock()
_PROJECTS_CACHE: dict[str, Any] = {"data": None}  # None means not yet fetched

# ---------------------------------------------------------------------------
# Agent lookup — built once from agents.json at import time
# ---------------------------------------------------------------------------

_AGENTS_JSON_PATH = Path(__file__).resolve().parents[1] / "agents.json"

def _load_agent_lookup() -> dict[int, str]:
    try:
        raw = json.loads(_AGENTS_JSON_PATH.read_text(encoding="utf-8"))
        return {int(entry["id"]): str(entry["name"]) for entry in raw if "id" in entry and "name" in entry}
    except Exception:
        return {}

_AGENT_LOOKUP: dict[int, str] = _load_agent_lookup()

# ---------------------------------------------------------------------------
# HaloPSA projects to fetch
# ---------------------------------------------------------------------------

_HALO_TEAM_IDS = [50]
_HALO_STATUS_IDS = [2, 4, 21, 23]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise HTTPException(
            status_code=500,
            detail=f"Missing required environment variable: {name}",
        )
    return value


async def _halo_auth(force_refresh: bool = False) -> str:
    """Obtain a Bearer token from HaloPSA via OAuth2 client credentials."""
    auth_url = _get_required_env("HALOPSA_AUTH_URL")
    client_id = _get_required_env("HALOPSA_CLIENT_ID")
    client_secret = _get_required_env("HALOPSA_CLIENT_SECRET")
    scope = os.getenv("HALOPSA_SCOPE", "all")
    tenant = os.getenv("HALOPSA_TENANT")

    if not force_refresh:
        now = time.monotonic()
        async with _HALO_TOKEN_LOCK:
            cached_token = _HALO_TOKEN_CACHE.get("access_token")
            expires_at = float(_HALO_TOKEN_CACHE.get("expires_at") or 0.0)
            if cached_token and expires_at > now:
                return str(cached_token)

    auth_payload: dict[str, Any] = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": scope,
    }
    if tenant:
        auth_payload["tenant"] = tenant

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(auth_url, data=auth_payload, headers=headers)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={"message": "HaloPSA auth failed", "upstream": upstream_detail},
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach HaloPSA auth endpoint: {str(exc)}",
        ) from exc

    try:
        auth_response = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA auth returned a non-JSON response",
        ) from exc

    access_token = auth_response.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA auth response is missing access_token",
        )

    expires_in = int(auth_response.get("expires_in") or 3600)
    safe_ttl = max(expires_in - 30, 30)
    async with _HALO_TOKEN_LOCK:
        _HALO_TOKEN_CACHE["access_token"] = access_token
        _HALO_TOKEN_CACHE["expires_at"] = time.monotonic() + safe_ttl

    return str(access_token)


def _is_project(ticket: Any) -> bool:
    """
    Return True only if the ticket is a top-level project.
    HaloPSA subtasks carry a 'parent_id' key — those must be excluded.
    """
    if not isinstance(ticket, dict):
        return False
    return "parent_id" not in ticket


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------


@router.get("/projects")
async def get_projects(force_refresh: bool = False):
    """
    Fetch active projects from HaloPSA for the Automation & AI team.

    Filters applied:
    - team: 50  (Automation & AI)
    - status: 2, 4, 21, 23
    - Excludes sub-tasks (any ticket that contains a 'parent_id' field).

    Results are cached in-memory until force_refresh=true is passed
    (triggered by the Refresh button on the UI).
    """
    # Return cached data if available and no explicit refresh requested
    if not force_refresh:
        async with _PROJECTS_CACHE_LOCK:
            cached = _PROJECTS_CACHE["data"]
        if cached is not None:
            return cached

    resource_url = _get_required_env("HALOPSA_RESOURCE_URL").rstrip("/")
    projects_url = f"{resource_url}/api/Projects"

    access_token = await _halo_auth(force_refresh=force_refresh)

    # Build query params — matches Postman: team=50&status=2, 4, 21, 23
    params = {
        "team": _HALO_TEAM_IDS[0],
        "status": ", ".join(str(s) for s in _HALO_STATUS_IDS),
    }

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(projects_url, params=params, headers=headers)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={"message": "HaloPSA projects request failed", "upstream": upstream_detail},
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach HaloPSA projects endpoint: {str(exc)}",
        ) from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA returned a non-JSON response",
        ) from exc

    # HaloPSA wraps results in a 'tickets' key
    raw_tickets: list[Any] = []
    if isinstance(payload, dict):
        raw_tickets = payload.get("tickets") or []
    elif isinstance(payload, list):
        raw_tickets = payload

    # Keep only top-level projects (no parent_id key) and inject agent_name
    projects = []
    for ticket in raw_tickets:
        if not _is_project(ticket):
            continue
        enriched = dict(ticket)
        enriched["agent_name"] = _AGENT_LOOKUP.get(int(ticket.get("agent_id") or 0), "Unassigned")
        projects.append(enriched)

    result = {
        "record_count": len(projects),
        "projects": projects,
    }

    # Store in cache
    async with _PROJECTS_CACHE_LOCK:
        _PROJECTS_CACHE["data"] = result

    return result
