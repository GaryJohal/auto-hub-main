import asyncio
import json
import os
import time
from typing import Any, Callable, Coroutine

import httpx
from fastapi import HTTPException
from openai import AsyncOpenAI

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


async def generate_gamma_prompt(data: dict[str, Any]) -> str:
    """Use OpenAI to produce a rich, section-structured prompt for Gamma."""
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        raise HTTPException(status_code=500, detail="Missing required environment variable: OPENAI_API_KEY")

    model = os.getenv("OPENAI_VISION_MODEL", "gpt-4o")
    openai_client = AsyncOpenAI(api_key=openai_key)

    priority_rows = data.get("priority_rows") or []
    team_rows = data.get("team_rows") or []
    inventory_data = data.get("inventory_data") or {}
    patch_data = data.get("patch_data") or {}
    backup_insights = data.get("backup_insights") or {}
    csat_reviews = data.get("csat_reviews") or []
    teamgps_records = data.get("teamgps_records") or []

    system_prompt = (
        "You are an expert MSP business analyst writing a structured content brief for Gamma AI "
        "to generate a 12-slide executive business review presentation. "
        "The deck must follow this exact slide order - write one clearly labelled section per slide:\n\n"
        "SLIDE 1 - COVER: Show the client name and the deck type (QBR or MBR) prominently. "
        "Keep the cover concise and executive-ready.\n"
        "SLIDE 2 - AGENDA: Provide a bullet list of the session agenda in this order: "
        "Recap, Inventory True-up, SLA Metrics, Team-wise Ticket Volume, Patch Compliance, "
        "Backup Compliance, Todos, Risk Radar, Action Plan, Next Steps, Questions, Thank You.\n"
        "SLIDE 3 - INVENTORY TRUE-UP: Show total device count, device-type breakdown "
        "(workstations, servers, network, etc.), and notable changes versus the previous period. "
        "Prefer KPI tiles plus a distribution chart.\n"
        "SLIDE 4 - SLA METRICS: Show current versus previous period SLA compliance by priority "
        "(Critical, High, Medium, Low). Highlight breaches, trends, and deltas with a comparison table or chart.\n"
        "SLIDE 5 - TEAM-WISE TICKET VOLUME: Show ticket counts by team or agent, including open versus closed, "
        "busiest teams, and workload distribution. Prefer a bar chart.\n"
        "SLIDE 6 - PATCH COMPLIANCE: Show fully patched count, pending/failed/missing breakdown, "
        "overall compliance percentage, and key risks from unpatched endpoints. Prefer a donut or bar chart.\n"
        "SLIDE 7 - BACKUP COMPLIANCE: Show backup success rate, failures, jobs at risk, "
        "and any clients or devices with repeated failures. Use status tiles and a concise summary.\n"
        "SLIDE 8 - TODOS: Show concrete action items, owners, and due dates where known. "
        "Format as a table or checklist.\n"
        "SLIDE 9 - RISK RADAR: Show the top 3-5 operational or security risks identified this period, "
        "including risk level, description, and recommended mitigation.\n"
        "SLIDE 10 - ACTION PLAN: Show a prioritized 30/60/90-day action plan with owner and expected outcome.\n"
        "SLIDE 11 - NEXT STEPS: Show upcoming initiatives, planned improvements, and immediate next steps.\n"
        "SLIDE 12 - THANK YOU: Close with a short thank-you message for the client.\n\n"
        "Rules: Use the exact section headings above. Use real numbers from the supplied data wherever possible. "
        "Professional, executive tone. No JSON and no slide numbers in the output text - headings only."
    )

    data_summary = f"""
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

    response = await openai_client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    f"Write the 12-slide Gamma content brief for this MSP business review. "
                    f"Follow the exact slide order from your instructions.\n\n{data_summary}"
                ),
            },
        ],
        max_tokens=4000,
    )
    return str(response.choices[0].message.content or "").strip()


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
