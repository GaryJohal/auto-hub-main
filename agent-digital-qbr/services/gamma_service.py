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
        Create a 12-slide executive business review presentation with a modern, clean, and professional design.

        THEME & DESIGN GUIDELINES:

        * Use a minimal, corporate design with a consistent color palette (dark blue, white, and subtle accent color like teal or purple)
        * Use clean sans-serif fonts with strong hierarchy (bold headings, clear subtext)
        * Include subtle icons, data visualizations, and whitespace for readability
        * Prefer visual storytelling over text-heavy slides
        * Use charts (bar, donut, line, pie) wherever applicable
        * Maintain consistent layout, spacing, and alignment across all slides
        * Use KPI tiles, icons, and highlights to emphasize key metrics
        * Slides should look premium, modern, and client-facing

        STRUCTURE (FOLLOW THIS ORDER WHERE DATA IS AVAILABLE):

        SLIDE 1 - COVER

        * Display client name and report type (QBR/MBR) prominently
        * Include subtitle (time period or reporting month)
        * Minimal and visually appealing layout

        SLIDE 2 - AGENDA

        * Bullet list of:
        Recap
        Inventory True-up
        SLA Metrics
        Team-wise Ticket Volume
        Patch Compliance
        Backup Compliance
        Todos
        Risk Radar
        Action Plan
        Next Steps
        Questions
        Thank You

        SLIDE 3 - INVENTORY TRUE-UP

        * Show total device count
        * Breakdown by type (workstations, servers, network, others)
        * Highlight changes vs previous period
        * Use KPI tiles + distribution chart

        SLIDE 4 - SLA METRICS
        * Create this slide ONLY if ANY SLA-related data is present (ticket resolution time, response time, priority, breaches, etc.)
        * Normalize SLA data into the following structure if raw data is unstructured:
        - Critical (P1)
        - High (P2)
        - Medium (P3)
        - Low (P4)
        * For each priority, calculate or extract:
        - SLA Target %
        - SLA Achieved %
        - Breach Count (if available)
        * Minimum font sizes:
        - Chart title: Large and bold
        - Axis labels: Medium (clearly readable)
        - Data labels: Medium (not small or compressed)
        * If exact SLA % is not available:
        - Infer SLA performance using:
            - Breach count
            - Resolution delays
            - Escalations
        - Present as:
            "SLA performance indicates X% estimated compliance"
        * Always include:
        - Comparison vs previous period (if available)
        - Highlight best and worst performing priority
        * Visualization (MANDATORY if data exists):
        - Use grouped bar chart:
            X-axis: Priority
            Y-axis: SLA %
            Series: Target vs Achieved
        * Add 2–3 insights:
        - Example:
            - "Critical SLA dropped due to delayed escalations"
            - "High priority tickets remained within acceptable thresholds"
        * If SLA data is partial:
        - Still create slide with available priorities
        - Do NOT skip slide

        SLIDE 5 - TEAM-WISE TICKET VOLUME

        * Show ticket count by team/agent
        * Include open vs closed tickets
        * Highlight busiest teams
        * Use bar chart

        SLIDE 6 - PATCH COMPLIANCE

        * Show fully patched vs pending/failed/missing
        * Include compliance percentage
        * Highlight risks
        * Use donut or pie chart

        SLIDE 7 - BACKUP COMPLIANCE / BACKUP HEALTH
 
        * Create this slide if ANY backup-related data is present (job status, success/failure logs, alerts, backup reports)
        
        * Normalize backup data into:
        - Total Jobs
        - Successful Jobs
        - Failed Jobs
        - Success Rate (%)
        
        * If raw numbers are not directly available:
        - Derive counts from logs or status fields (Success, Failed, Warning, Missed)
        
        * KPI Tiles (MANDATORY):
        - Total Successful Backups
        - Total Failed Backups
        - Success Rate %
        
        * Failure Analysis (VERY IMPORTANT):
        - Break down failures by:
            - Client / Environment OR
            - Backup type (server, workstation, M365, etc.)
        - Identify top contributor to failures
        
        * Define “At-Risk Backups” as:
        - Repeated failures
        - Missed schedules
        - Warning states
        - Jobs with last success older than threshold
        
        * Visualization:
        - Use stacked bar OR horizontal bar chart for:
            - Success vs Failure by client or environment
        
        * Insights (MANDATORY – 2 to 3 points):
        - Highlight top failing client/environment
        - Mention % contribution to total failures
        - Suggest root causes (storage, network, misconfiguration, agent issues)
        
        * Priority Insight Box (like executive callout):
        - Example:
            "Client X accounts for 65% of failures — immediate remediation required"
        
        * If data is partial:
        - Still generate KPIs using available data
        - Do NOT skip slide
        
        * If only success rate is available:
        - Show KPI + short insight

        SLIDE 8 - TODOS

        * List action items
        * Include owner and due date
        * Use checklist or table format

        SLIDE 9 - RISK RADAR

        * Highlight top 3–5 risks
        * Include risk level, description, and mitigation
        * Use visual indicators (color-coded severity)

        SLIDE 10 - ACTION PLAN

        * Show 30/60/90-day plan
        * Include priority, owner, and expected outcome
        * Use timeline or structured table

        SLIDE 11 - NEXT STEPS

        * List upcoming initiatives and immediate actions
        * Keep concise and forward-looking

        SLIDE 12 - THANK YOU

        * Short thank-you message
        * Optional contact or support line

        IMPORTANT RULE (VERY STRICT):

        * Only create a slide if relevant data is available
        * If data for a section is missing, skip that slide entirely
        * Do NOT create empty slides or placeholder content
        * Do NOT guess or fabricate data
        * Example: If patch data is available → create Patch Compliance slide with proper charts
        * If patch data is NOT available → completely omit that slide

        CONTENT RULES:

        * Use concise, executive-level language
        * Prefer bullet points over paragraphs
        * Use real numbers when available
        * Avoid clutter — keep slides clean and readable
        * Focus on insights, trends, and outcomes rather than raw data

        CHART RENDERING RULES (CRITICAL):
 
        * Charts must be clean, readable, and non-overlapping
        
        * Bar charts:
        - Limit to max 4 categories (P1–P4 only)
        - Use horizontal bars if labels are long
        - Ensure enough spacing between bars
        - Do NOT allow bars to touch or overlap
        
        * Data labels:
        - Show only if space allows
        - Otherwise hide labels and rely on axis scale
        - NEVER allow labels to overlap
        
        * Chart size:
        - Each chart must occupy sufficient width (minimum 40% of slide)
        - Avoid squeezing multiple charts into small space
        
        * Axis rules:
        - Keep Y-axis fixed (0–100 for SLA)
        - Avoid dense gridlines
        
        * If labels collide OR chart looks dense:
        → Remove labels OR split into separate slide
        
        * NEVER overlay:
        - Insight cards on charts
        - Text on graph area

        * Minimum font sizes:
        - Chart title: Large and bold
        - Axis labels: Medium (clearly readable)
        - Data labels: Medium (not small or compressed)

        OUTPUT FORMAT:

        * Clearly separate each slide with headings (e.g., "SLIDE 1 - COVER")
        * Do not include slide numbers beyond headings
        * Do not include JSON or code formatting

        NOTE: The live client data for this presentation is provided below.
        Use it to populate all slides accurately. Only include slides for which data is present.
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
