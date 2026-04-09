import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException

from routes.haloPSA_route import DateWindow, inventory_count, priority_sla_tickets, team_wise_tickets
from routes.teamGPS_route import fetch_scorecard as fetch_teamgps_scorecard
from routes.teamGPS_route import fetch_csat as fetch_teamgps_csat
from routes.sharepoint_route import (
    _resolve_generation_period,
    _normalize_rows,
    SharePointGenerateRequest,
)
from services.gamma_service import (
    generate_gamma_prompt,
    submit_to_gamma,
    poll_gamma_generation,
    fetch_gamma_generation,
    store_generation,
    get_generation,
    get_gamma_api_key,
    _GAMMA_POLL_LOCK,
)

router = APIRouter()


@router.post("/gamma/generate-deck")
async def gamma_generate_deck(body: SharePointGenerateRequest):
    """
    Collect all data (HaloPSA, TeamGPS, CSAT), generate an AI prompt via OpenAI,
    submit to Gamma for PPT generation, and return the generationId immediately.
    A background task polls Gamma every minute for completion.
    """
    period = _resolve_generation_period(body)
    report_window: DateWindow = period["window"]

    # Fetch all data sources in parallel
    csat_result, teamgps_result, priority_result, team_result = await asyncio.gather(
        fetch_teamgps_csat(
            page=1,
            fetch_all=True,
            from_submitted_date=report_window.current_start,
            to_submitted_date=report_window.current_end_inclusive,
        ),
        fetch_teamgps_scorecard(
            partner=str(body.client_name or "").strip(),
            start_date=report_window.current_start,
            end_date=report_window.current_end_inclusive,
        ),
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
        return_exceptions=True,
    )

    csat_reviews: list[dict[str, Any]] = []
    csat_error = ""
    if isinstance(csat_result, Exception):
        csat_error = str(csat_result)
    else:
        csat_reviews = list(((csat_result or {}).get("data") or {}).get("results") or [])

    teamgps_records: list[dict[str, Any]] = []
    teamgps_error = ""
    if isinstance(teamgps_result, Exception):
        teamgps_error = str(teamgps_result)
    else:
        teamgps_records = list((((teamgps_result or {}).get("data") or {}).get("data")) or [])

    if isinstance(priority_result, Exception):
        raise HTTPException(status_code=502, detail=f"HaloPSA priority data error: {str(priority_result)}")
    if isinstance(team_result, Exception):
        raise HTTPException(status_code=502, detail=f"HaloPSA team data error: {str(team_result)}")

    priority_rows = _normalize_rows(priority_result)
    team_rows = _normalize_rows(team_result)

    inventory_data: dict[str, Any] | None = None
    try:
        inventory_data = await inventory_count(
            body.client_name,
            force_refresh_auth=body.force_refresh_auth,
            use_cache=True,
        )
    except Exception as exc:
        inventory_data = {"error": str(exc)}

    data_payload = {
        "client_name": body.client_name,
        "deck_type": period["deck_type"],
        "review_title": period["review_title"],
        "review_period_label": period["review_period_label"],
        "current_range_label": f"{report_window.current_start.isoformat()} to {report_window.current_end_inclusive.isoformat()}",
        "previous_range_label": f"{report_window.previous_start.isoformat()} to {report_window.previous_end_inclusive.isoformat()}",
        "priority_rows": priority_rows,
        "team_rows": team_rows,
        "inventory_data": inventory_data,
        "patch_data": None,
        "backup_insights": None,
        "csat_reviews": csat_reviews,
        "teamgps_records": teamgps_records,
    }

    gamma_prompt = await generate_gamma_prompt(data_payload)
    api_key = get_gamma_api_key()
    generation_id = await submit_to_gamma(gamma_prompt, api_key)

    store_generation(
        generation_id,
        {
            "client_name": body.client_name,
            "review_period_label": period["review_period_label"],
            "deck_type": period["deck_type"],
            "source": "standalone",
        },
    )

    asyncio.create_task(poll_gamma_generation(generation_id, api_key))

    return {
        "message": "Gamma deck generation started. Poll /gamma/generations/{generationId} for status.",
        "generationId": generation_id,
        "status": "processing",
        "client_name": body.client_name,
        "review_period_label": period["review_period_label"],
        "deck_type": period["deck_type"],
        "warnings": {
            "csat_error": csat_error or None,
            "teamgps_error": teamgps_error or None,
        },
    }


@router.get("/gamma/generations/{generation_id}")
async def gamma_get_generation(generation_id: str):
    """
    Returns the current status of a Gamma generation.
    Reads from the shared in-memory store (updated by the background poller),
    or falls back to a live Gamma API call if not tracked locally.
    """
    async with _GAMMA_POLL_LOCK:
        cached = get_generation(generation_id)

    if cached:
        return {
            "generationId": generation_id,
            "status": cached.get("status"),
            "poll_attempts": cached.get("poll_attempts", 0),
            "client_name": cached.get("client_name"),
            "review_period_label": cached.get("review_period_label"),
            "deck_type": cached.get("deck_type"),
            "source": cached.get("source"),
            "started_at": cached.get("started_at"),
            "last_error": cached.get("last_error"),
            "on_complete_error": cached.get("on_complete_error"),
            "result": cached.get("result"),
        }

    # Not tracked locally — hit Gamma directly
    api_key = get_gamma_api_key()
    data = await fetch_gamma_generation(generation_id, api_key)
    return {
        "generationId": generation_id,
        "status": data.get("status"),
        "result": data,
    }
