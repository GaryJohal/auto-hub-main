import asyncio
from datetime import date
import time
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
import httpx

from config import API_KEY, API_URL, CSAT_API_URL, TEAM_GPS_CACHE_TTL_SECONDS

router = APIRouter()

BASE_PAYLOAD = {
    "identifiers": [],
    "emails": [
        "aman.diwedi.ad@yopmail.com",
        "matt.murdock@yopmail.com",
    ],
}
DEFAULT_START_DATE = date(2026, 1, 1)
DEFAULT_END_DATE = date(2026, 3, 31)
_TREND_SCORECARD_CACHE: dict[str, tuple[float, Any]] = {}
_TREND_SCORECARD_CACHE_LOCK = asyncio.Lock()
_CSAT_CACHE: dict[str, tuple[float, Any]] = {}
_CSAT_CACHE_LOCK = asyncio.Lock()


@router.get("/trend-scorecard")
async def fetch_scorecard(
    partner: Literal["Milner", "Acrisure"] = "Milner",
    start_date: date | None = None,
    end_date: date | None = None,
    force_refresh: bool = False,
):
    effective_start_date = start_date or DEFAULT_START_DATE
    effective_end_date = end_date or DEFAULT_END_DATE

    if effective_start_date > effective_end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date must be earlier than or equal to end_date",
        )

    headers = {"x-api-key": API_KEY}
    payload = {
        **BASE_PAYLOAD,
        "start_date": effective_start_date.isoformat(),
        "end_date": effective_end_date.isoformat(),
        "partner": partner,
    }
    cache_key = f"{partner}:{effective_start_date.isoformat()}:{effective_end_date.isoformat()}"

    if TEAM_GPS_CACHE_TTL_SECONDS > 0 and not force_refresh:
        now = time.monotonic()
        async with _TREND_SCORECARD_CACHE_LOCK:
            cached = _TREND_SCORECARD_CACHE.get(cache_key)
            if cached and cached[0] > now:
                return cached[1]
            if cached:
                _TREND_SCORECARD_CACHE.pop(cache_key, None)

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(API_URL, headers=headers, json=payload)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass

        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "Team GPS API returned an error",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach Team GPS API: {str(exc)}",
        ) from exc

    try:
        parsed_response = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Team GPS API returned a non-JSON response",
        ) from exc

    if TEAM_GPS_CACHE_TTL_SECONDS > 0:
        expires_at = time.monotonic() + TEAM_GPS_CACHE_TTL_SECONDS
        async with _TREND_SCORECARD_CACHE_LOCK:
            _TREND_SCORECARD_CACHE[cache_key] = (expires_at, parsed_response)

    return parsed_response


async def _fetch_csat_page(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    page: int,
    from_submitted_date: date | None = None,
    to_submitted_date: date | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {"page": page}
    if from_submitted_date is not None:
        params["from_submitted_date"] = from_submitted_date.isoformat()
    if to_submitted_date is not None:
        params["to_submitted_date"] = to_submitted_date.isoformat()

    try:
        response = await client.get(CSAT_API_URL, headers=headers, params=params)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass

        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "Team GPS CSAT API returned an error",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach Team GPS CSAT API: {str(exc)}",
        ) from exc

    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Team GPS CSAT API returned a non-JSON response",
        ) from exc


@router.get("/csat")
async def fetch_csat(
    page: int = 1,
    fetch_all: bool = False,
    from_submitted_date: date | None = None,
    to_submitted_date: date | None = None,
    force_refresh: bool = False,
):
    if page < 1:
        raise HTTPException(status_code=400, detail="page must be greater than 0")

    if (
        from_submitted_date is not None
        and to_submitted_date is not None
        and from_submitted_date > to_submitted_date
    ):
        raise HTTPException(
            status_code=400,
            detail="from_submitted_date must be earlier than or equal to to_submitted_date",
        )

    date_key = f"{from_submitted_date or 'none'}:{to_submitted_date or 'none'}"
    cache_key = f"{'all' if fetch_all else f'page:{page}'}:{date_key}"
    if TEAM_GPS_CACHE_TTL_SECONDS > 0 and not force_refresh:
        now = time.monotonic()
        async with _CSAT_CACHE_LOCK:
            cached = _CSAT_CACHE.get(cache_key)
            if cached and cached[0] > now:
                return cached[1]
            if cached:
                _CSAT_CACHE.pop(cache_key, None)

    headers = {"x-api-key": API_KEY}
    async with httpx.AsyncClient(timeout=25.0) as client:
        first_page = await _fetch_csat_page(
            client,
            headers,
            1 if fetch_all else page,
            from_submitted_date=from_submitted_date,
            to_submitted_date=to_submitted_date,
        )

        if not fetch_all:
            parsed_response = first_page
        else:
            data = first_page.get("data", {})
            total_pages = int(data.get("total_pages") or 1)
            combined_results = list(data.get("results") or [])

            if total_pages > 1:
                tasks = [
                    _fetch_csat_page(
                        client,
                        headers,
                        next_page,
                        from_submitted_date=from_submitted_date,
                        to_submitted_date=to_submitted_date,
                    )
                    for next_page in range(2, total_pages + 1)
                ]
                remaining_pages = await asyncio.gather(*tasks)
                for page_payload in remaining_pages:
                    page_data = page_payload.get("data", {})
                    combined_results.extend(page_data.get("results") or [])

            parsed_response = {
                "message": first_page.get("message", "CSAT reviews fetched successfully."),
                "data": {
                    "current": 1,
                    "total": len(combined_results),
                    "total_pages": 1,
                    "results": combined_results,
                },
            }

    if TEAM_GPS_CACHE_TTL_SECONDS > 0:
        expires_at = time.monotonic() + TEAM_GPS_CACHE_TTL_SECONDS
        async with _CSAT_CACHE_LOCK:
            _CSAT_CACHE[cache_key] = (expires_at, parsed_response)

    return parsed_response
