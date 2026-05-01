import asyncio
import json
import os
import time
from typing import Any, Callable, Coroutine

import httpx
from fastapi import HTTPException

GAMMA_API_BASE = "https://public-api.gamma.app/v1.0"
GAMMA_THEME_ID = "89pgnqjdk262yiv"
GAMMA_FOLDER_ID = "wrmymg7iny6qv8b"

# Shared in-memory state store for all Gamma generations
_GAMMA_GENERATIONS: dict[str, dict[str, Any]] = {}
_GAMMA_POLL_LOCK = asyncio.Lock()


def get_gamma_api_key() -> str:
    value = os.getenv("GAMMA_API_KEY")
    if not value:
        raise HTTPException(status_code=500, detail="Missing required environment variable: GAMMA_API_KEY")
    return value


def _has_report_data(d: dict | None) -> bool:
    """Return True only when a report dict has real content and no extraction error."""
    if not d or not isinstance(d, dict):
        return False
    if d.get("error"):
        return False
    return any(v is not None and v != "" and v != [] and v != {} for v in d.values())


def generate_gamma_prompt(data: dict[str, Any]) -> str:
    """Combine the static slide-structure prompt with the live client data block for Gamma."""
    priority_rows = data.get("priority_rows") or []
    team_rows = data.get("team_rows") or []
    inventory_data = data.get("inventory_data") or {}
    patch_data = data.get("patch_data") or {}
    backup_insights = data.get("backup_insights") or {}
    csat_reviews = data.get("csat_reviews") or []
    teamgps_records = data.get("teamgps_records") or []

    has_patch = _has_report_data(patch_data)
    has_backup = _has_report_data(backup_insights)

    patch_slide_instructions = """
        --------------------------------
        PATCH COMPLIANCE
        --------------------------------
        Use TABLE:
        - Total systems
        - Patched
        - Unpatched
        - Compliance %
""" if has_patch else ""

    backup_slide_instructions = """
        --------------------------------
        BACKUP COMPLIANCE
        --------------------------------
        Show:
        - Total backups
        - Failed backups
        - Success rate %

        Layout:
        - KPI tiles (top)
        - Table (bottom)
""" if has_backup else ""

    omitted_note = ""
    if not has_patch and not has_backup:
        omitted_note = "        - OMIT patch compliance and backup health slides entirely — no report data was provided\n"
    elif not has_patch:
        omitted_note = "        - OMIT the patch compliance slide — no patch report data was provided\n"
    elif not has_backup:
        omitted_note = "        - OMIT the backup health slide — no backup report data was provided\n"

    gamma_prompt = f"""
        Create a Executive Business Review ({data.get('deck_type', 'QBR')}) presentation with a premium, client-ready design.

        --------------------------------
        THEME & DESIGN (STRICT)
        --------------------------------
        - Modern dark theme (dark blue background, white text, teal accents)
        - Clean sans-serif font with strong hierarchy
        - Slides must be simple, clean, and readable on large screens
        - Focus on clarity over visual complexity

        --------------------------------
        LAYOUT CONTROL (CRITICAL)
        --------------------------------
        - Clean grid layout
        - Balanced spacing
        - No overlapping elements

        Maximum per slide:
        - 1 table + 2 insight boxes
        - OR KPI tiles + 1 table

        NEVER:
        - Overlay text on tables
        - Use crowded layouts
        - Add too many sections

        If content is too much:
        → Split into multiple slides automatically

        --------------------------------
        SMART VISUALIZATION ENGINE
        --------------------------------
        ONLY ONE visualization type is permitted: TABLE

        STRICTLY FORBIDDEN:
        - Pie charts
        - Bar charts
        - Line charts
        - Any graphs

        Always use tables for clarity and consistency

        PRIORITY:
        Readability > Visual appeal > Completeness

        --------------------------------
        TABLE DESIGN RULES
        --------------------------------
        - Max 5–6 rows
        - Clear columns (Metric, Value, Target, Comparison)
        - Highlight:
        * Best performer
        * Risk areas
        - Keep spacing clean
        - Do NOT overload columns

        --------------------------------
        SLA METRICS
        --------------------------------
        - Priority (P1–P4)
        - SLA Achieved %
        - SLA Target %
        - Ticket count

        If data is partial:
        → Mark as "Preliminary" or "Early trend"

        Always use TABLE format

        --------------------------------
        TICKET VOLUME
        --------------------------------
        Always use TABLE
{backup_slide_instructions}{patch_slide_instructions}
        --------------------------------
        INVENTORY
        --------------------------------
        Use:
        - KPI tiles + table

        --------------------------------
        TODOS / RISKS / ACTION PLAN
        --------------------------------
        - Max 5 items
        - Include owner and priority if available

        --------------------------------
        INSIGHT RULES
        --------------------------------
        - 1–2 insights per slide
        - Use specific executive language

        BAD:
        "Performance is strong"

        GOOD:
        "P2 SLA at 64% across 436 tickets — below target, requires attention"

        --------------------------------
        FAILSAFE RULE
        --------------------------------
        If slide becomes cluttered:
        1. Reduce content
        2. Simplify table
        3. Split into multiple slides

        --------------------------------
        STRICT RULE
        --------------------------------
        - Only skip a slide if its data section below is marked as NOT PROVIDED
{omitted_note}        - If partial data exists → still create slide

        --------------------------------
        OUTPUT FORMAT
        --------------------------------
        - SLIDE 1 - COVER
        - SLIDE 2 - AGENDA
        - etc.

        - No JSON
        - No code blocks
    """

    patch_block = f"""
=== PATCH COMPLIANCE DATA ===
{json.dumps(patch_data, indent=2, default=str)}
""" if has_patch else """
=== PATCH COMPLIANCE DATA ===
NOT PROVIDED — do not generate a patch compliance slide
"""

    backup_block = f"""
=== BACKUP HEALTH DATA ===
{json.dumps(backup_insights, indent=2, default=str)}
""" if has_backup else """
=== BACKUP HEALTH DATA ===
NOT PROVIDED — do not generate a backup health slide
"""

    data_block = f"""
CLIENT: {data.get('client_name', 'Unknown')}
DECK TYPE: {data.get('deck_type', 'QBR')}
REVIEW TYPE: {data.get('review_title', 'Business Review')}
PERIOD: {data.get('review_period_label', '')}
DATE RANGE: {data.get('current_range_label', '')}
PREVIOUS PERIOD: {data.get('previous_range_label', '')}

=== TICKET PRIORITY & SLA DATA ===
{json.dumps(priority_rows, indent=2, default=str)}

=== TEAM PERFORMANCE DATA ===
{json.dumps(team_rows, indent=2, default=str)}

=== INVENTORY DATA ===
{json.dumps(inventory_data, indent=2, default=str)}
{patch_block}{backup_block}
=== ENGINEER UTILIZATION (TeamGPS) ===
{json.dumps(teamgps_records[:20], indent=2, default=str)}

=== CSAT REVIEWS (sample) ===
{json.dumps(csat_reviews[:10], indent=2, default=str)}
"""

    return f"{gamma_prompt}\n\n{data_block}"


async def submit_to_gamma(prompt: str, api_key: str) -> str:
    """POST to Gamma API and return the generationId."""
    payload = {
        "inputText": prompt,
        "textMode": "generate",
        "format": "presentation",
        "themeId": GAMMA_THEME_ID,
        "numCards": 12,
        "cardSplit": "auto",
        "additionalInstructions": (
            "Use a modern MSP executive dashboard aesthetic:\n"
            "- Clean, minimal layout with subtle borders and section dividers\n"
            "- KPI tiles, charts, and visual summaries prioritized over paragraphs\n"
            "- Clear legends and labels on all visuals\n"
            "- Consistent spacing, typography, and alignment\n"
            "- Strategic, professional tone suitable for executive QBRs\n"
            "- Apply company branding colors if available; otherwise use theme defaults.\n\n"
            "Follow the supplied 12-slide structure exactly. Do not add, remove, or reorder slides.\n\n"
            "Transform the provided analysis into a highly visual MSP performance dashboard presentation.\n\n"
            "Focus on:\n"
            "- Cover slide with client name and deck type\n"
            "- Agenda slide matching the requested business review flow\n"
            "- KPI tiles instead of paragraphs\n"
            "- Charts over text wherever data exists\n"
            "- Clear visual hierarchy with section headers and callout boxes\n\n"
            "Include:\n"
            "- Inventory true-up data\n"
            "- SLA comparison between current and previous periods\n"
            "- Team-wise ticket volume\n"
            "- Patch compliance and backup compliance\n"
            "- Todos, risk radar, action plan, and next steps\n"
            "- Final thank-you slide\n\n"
            "Ensure the presentation is concise, visually engaging, and suitable for executive review."
        ),
        "folderIds": [GAMMA_FOLDER_ID],
        "exportAs": "pptx",
        "textOptions": {
            "amount": "detailed",
            "tone": "professional",
            "audience": "MSP leaders",
            "language": "en",
        },
        "cardOptions": {
            "dimensions": "fluid",
            "headerFooter": {
                "topRight": {"type": "image", "source": "themeLogo", "size": "sm"},
                "bottomRight": {"type": "cardNumber"},
                "hideFromFirstCard": True,
                "hideFromLastCard": False,
            },
        },
        "sharingOptions": {
            "workspaceAccess": "view",
            "externalAccess": "noAccess",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{GAMMA_API_BASE}/generations",
                headers={
                    "X-API-KEY": api_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json=payload,
            )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail: Any = exc.response.text
        try:
            detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={"message": "Gamma API generation request failed", "upstream": detail},
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Unable to reach Gamma API: {str(exc)}") from exc

    try:
        result = response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Gamma API returned a non-JSON response") from exc

    generation_id = result.get("generationId") or result.get("id") or result.get("generation_id")
    if not generation_id:
        raise HTTPException(
            status_code=502,
            detail={"message": "Gamma API response missing generationId", "response": result},
        )
    return str(generation_id)


async def fetch_gamma_generation(generation_id: str, api_key: str) -> dict[str, Any]:
    """GET the current state of a Gamma generation from the API."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{GAMMA_API_BASE}/generations/{generation_id}",
                headers={"X-API-KEY": api_key, "Accept": "application/json"},
            )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        detail: Any = exc.response.text
        try:
            detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={"message": "Gamma API status check failed", "upstream": detail},
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Unable to reach Gamma API: {str(exc)}") from exc


def _extract_pptx_url(generation_data: dict[str, Any]) -> str | None:
    """Try known field names for the PPTX export URL in a completed Gamma response."""
    for key in ("exportUrl", "pptxUrl", "downloadUrl", "export_url", "file_url", "url"):
        url = generation_data.get(key)
        if url and isinstance(url, str):
            return url
    # Some APIs nest under exports array
    exports = generation_data.get("exports") or []
    for export in exports:
        if isinstance(export, dict):
            for key in ("url", "downloadUrl", "href"):
                url = export.get(key)
                if url and isinstance(url, str):
                    return url
    return None


async def poll_gamma_generation(
    generation_id: str,
    api_key: str,
    on_complete: Callable[[dict[str, Any]], Coroutine] | None = None,
) -> None:
    """
    Background task: polls Gamma every 60 seconds until status is terminal.
    Calls on_complete(generation_data) when the generation succeeds.
    Updates the shared _GAMMA_GENERATIONS store throughout.
    """
    max_polls = 30  # up to 30 minutes

    for attempt in range(max_polls):
        await asyncio.sleep(60)

        try:
            data = await fetch_gamma_generation(generation_id, api_key)
        except Exception as exc:
            async with _GAMMA_POLL_LOCK:
                if generation_id in _GAMMA_GENERATIONS:
                    _GAMMA_GENERATIONS[generation_id]["last_error"] = str(exc)
                    _GAMMA_GENERATIONS[generation_id]["poll_attempts"] = attempt + 1
            continue

        status = str(data.get("status") or "processing").lower()

        async with _GAMMA_POLL_LOCK:
            if generation_id in _GAMMA_GENERATIONS:
                _GAMMA_GENERATIONS[generation_id]["result"] = data
                _GAMMA_GENERATIONS[generation_id]["status"] = status
                _GAMMA_GENERATIONS[generation_id]["poll_attempts"] = attempt + 1
                _GAMMA_GENERATIONS[generation_id].pop("last_error", None)

        if status in ("completed", "done"):
            if on_complete:
                try:
                    await on_complete(data)
                except Exception as exc:
                    async with _GAMMA_POLL_LOCK:
                        if generation_id in _GAMMA_GENERATIONS:
                            _GAMMA_GENERATIONS[generation_id]["on_complete_error"] = str(exc)
            return

        if status in ("failed", "error"):
            return

    # Timed out
    async with _GAMMA_POLL_LOCK:
        if generation_id in _GAMMA_GENERATIONS:
            _GAMMA_GENERATIONS[generation_id]["status"] = "timeout"


def store_generation(generation_id: str, meta: dict[str, Any]) -> None:
    """Record a new generation in the shared store."""
    _GAMMA_GENERATIONS[generation_id] = {
        "status": "processing",
        "result": None,
        "started_at": time.time(),
        "poll_attempts": 0,
        **meta,
    }


def get_generation(generation_id: str) -> dict[str, Any] | None:
    return _GAMMA_GENERATIONS.get(generation_id)
