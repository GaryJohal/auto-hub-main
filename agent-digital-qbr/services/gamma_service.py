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


def generate_gamma_prompt(data: dict[str, Any]) -> str:
    """Combine the static slide-structure prompt with the live client data block for Gamma."""
    gamma_prompt = """
        Create a 12-slide Executive Business Review (QBR/MBR) presentation with a premium, client-facing design.
 
        --------------------------------
        THEME & DESIGN (STRICT)
        --------------------------------
        
        * Use a modern dark theme (dark blue background, white text, teal accents)
        * Clean sans-serif font with strong hierarchy
        * Slides must look like consulting (McKinsey / BCG style)
        * Prioritize readability over content density
        
        --------------------------------
        LAYOUT CONTROL (CRITICAL)
        --------------------------------
        
        * Maximum per slide:
        - 1 chart + 2 insight boxes
        - OR 2 charts ONLY (no insight boxes on top)
        
        * NEVER:
        - Overlap text, charts, or elements
        - Place insight cards on charts
        - Cram too much content
        
        * If content exceeds space:
        → Automatically split into multiple slides
        
        * Maintain:
        - Clear spacing
        - Balanced alignment
        - Large readable sections
        
        --------------------------------
        CHART DESIGN RULES (VERY STRICT)
        --------------------------------
        
        * Charts must be presentation-ready (readable from distance)
        
        * Font sizes:
        - Titles: Large & bold
        - Axis labels: Medium-large
        - Data labels: Medium (or hidden if cluttered)
        
        * Use:
        - Horizontal bar charts (preferred for readability)
        - Max 3–4 categories per chart
        
        * Data labels:
        - Show ONLY if clearly readable
        - Otherwise REMOVE them
        
        * Axis:
        - SLA charts must use 0–100 scale
        - Avoid cluttered gridlines
        
        * NEVER allow:
        - Overlapping labels
        - Tiny fonts
        - Cramped bars
        
        * If readability is compromised:
        → Increase size OR split into separate slide
        
        --------------------------------
        SLA METRICS (FIXED LOGIC + LAYOUT)
        --------------------------------
        
        * Create slide if ANY SLA data exists
        
        DATA HANDLING:
        * Normalize into:
        - P1 (Critical)
        - P2 (High)
        - P3 (Medium)
        - P4 (Low)
        
        * Include:
        - SLA Achieved %
        - SLA Target % (if available)
        - Ticket volume
        
        PARTIAL DATA RULE:
        * If data is partial (e.g. early month or low ticket count):
        → Label insights as "Preliminary" or "Early trend"
        → DO NOT claim strong conclusions
        
        VISUAL STRUCTURE (MANDATORY):
        → NEVER put everything in one slide
        
        USE THIS:
        
        Slide A:
        - Full-width Response SLA chart (horizontal bars)
        - 2 insight bullets below
        
        Slide B:
        - Full-width Resolution SLA chart
        - 2 insight bullets below
        
        INSIGHT RULES:
        * Always include ticket volume context
        * Do NOT say "strong performance" without full data
        * Example:
        "P2 SLA at 64% across 436 tickets — below target, requires focus"
        
        --------------------------------
        BACKUP COMPLIANCE (FIXED)
        --------------------------------
        
        * Show:
        - Total backups
        - Failed backups
        - Success rate %
        
        * Layout:
        - Top: 3 KPI tiles
        - Bottom: 1 full-width chart
        
        * Include:
        - Failure breakdown (by client or system)
        - Top contributor insight
        
        --------------------------------
        OTHER SLIDES (STANDARDIZED)
        --------------------------------
        
        * INVENTORY:
        - KPI tiles + device distribution chart
        
        * TICKET VOLUME:
        - 1 clean bar chart
        - Highlight busiest team
        
        * PATCH:
        - Donut chart + compliance %
        
        * TODOS / RISKS / ACTION PLAN:
        - Clean bullet format
        - Max 5 items
        
        --------------------------------
        GLOBAL CONTENT RULES
        --------------------------------
        
        * Max 5 bullets per section
        * No paragraphs
        * Use simple, executive language
        * Focus on insights, not raw data
        
        --------------------------------
        FAILSAFE RULE (VERY IMPORTANT)
        --------------------------------
        
        * If ANY visual becomes:
        - cluttered
        - overlapping
        - unreadable
        
        → IMMEDIATELY:
        1. Reduce content
        2. Remove labels
        3. OR split into multiple slides
        
        --------------------------------
        STRICT RULE
        --------------------------------
        
        * Only skip slide if ZERO related data exists
        * If partial data exists → still create slide with "limited data" note
        
        --------------------------------
        OUTPUT FORMAT
        --------------------------------
        
        * Clearly separate slides:
        "SLIDE 1 - COVER"
        "SLIDE 2 - AGENDA"
        etc.
        
        * No JSON
        * No code formatting
    """

    priority_rows = data.get("priority_rows") or []
    team_rows = data.get("team_rows") or []
    inventory_data = data.get("inventory_data") or {}
    patch_data = data.get("patch_data") or {}
    backup_insights = data.get("backup_insights") or {}
    csat_reviews = data.get("csat_reviews") or []
    teamgps_records = data.get("teamgps_records") or []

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

=== PATCH COMPLIANCE DATA ===
{json.dumps(patch_data, indent=2, default=str)}

=== BACKUP HEALTH DATA ===
{json.dumps(backup_insights, indent=2, default=str)}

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
