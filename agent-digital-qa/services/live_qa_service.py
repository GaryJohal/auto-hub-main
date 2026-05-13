"""
live_qa_service.py
------------------
Service layer for Live Ticket QA.
Fetches open/in-progress tickets from HaloPSA for enabled boards,
sends each to GPT for real-time compliance analysis, and persists
flag results to the live_qa_results table.

COST OPTIMIZATION:
- Set OPENAI_MODEL env var to control the model (default: gpt-4.1-mini)
- Use OPENAI_MODEL=gpt-4o-mini for ~30x cost reduction with good quality
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from threading import Lock

from openai import OpenAI

from services.db import get_db
from services.halo_service import _get_token
from services.ticket_qa_upsell_service import detect_upsell_opportunities

import httpx

logger = logging.getLogger("live_qa")

# Default model - can be overridden via env var for cost savings
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

_openai_client = None
_status_cache: dict[int, str] = {}  # Cache for status_id -> status_name mapping


def _get_openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


async def _fetch_status_lookup() -> dict[int, str]:
    """Fetch and cache the status lookup table from HaloPSA."""
    global _status_cache
    if _status_cache:
        return _status_cache

    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        return {}

    try:
        token = await _get_token()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(f"{base_url}/Status", headers=headers)
        r.raise_for_status()

        data = r.json()
        statuses = data if isinstance(data, list) else data.get("items", data.get("statuses", []))
        _status_cache = {int(s.get("id", 0)): s.get("name", "") for s in statuses if s.get("id")}
        logger.info(f"Loaded {len(_status_cache)} status mappings from HaloPSA")
        return _status_cache
    except Exception as exc:
        logger.warning(f"Failed to fetch status lookup: {exc}")
        # Return a basic fallback mapping
        return {
            1: "New",
            2: "In Progress",
            3: "Action Required",
            4: "Waiting on Client",
            5: "Waiting parts/repair/vendor",
        }


def _get_status_name(status_id: int | str | None, status_lookup: dict[int, str]) -> str:
    """Get the human-readable status name from status_id."""
    if status_id is None:
        return ""
    try:
        sid = int(status_id)
        return status_lookup.get(sid, f"Status {sid}")
    except (ValueError, TypeError):
        return str(status_id) if status_id else ""


# ── Global config (upsell toggle) ───────────────────────────────────────────

def get_live_qa_global_config() -> dict:
    """Return global Live QA feature toggles."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT upsell_enabled FROM live_qa_global_config WHERE id = 1")
            row = cur.fetchone()
            return {"upsell_enabled": bool(row["upsell_enabled"])} if row else {"upsell_enabled": True}


def update_live_qa_global_config(upsell_enabled: bool) -> dict:
    """Persist global Live QA feature toggles."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO live_qa_global_config (id, upsell_enabled, updated_at)
                   VALUES (1, %s, NOW())
                   ON CONFLICT (id) DO UPDATE
                     SET upsell_enabled = EXCLUDED.upsell_enabled,
                         updated_at     = NOW()
                   RETURNING upsell_enabled""",
                (upsell_enabled,),
            )
            row = cur.fetchone()
            return {"upsell_enabled": bool(row["upsell_enabled"])}


# ── Config helpers ───────────────────────────────────────────────────────────

def get_enabled_boards() -> list[dict]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM live_qa_config ORDER BY board_name")
            return [dict(r) for r in cur.fetchall()]


def set_board_enabled(board_name: str, is_enabled: bool) -> dict:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO live_qa_config (board_name, is_enabled)
                   VALUES (%s, %s)
                   ON CONFLICT (board_name) DO UPDATE SET is_enabled = EXCLUDED.is_enabled, updated_at = NOW()
                   RETURNING *""",
                (board_name, is_enabled),
            )
            return dict(cur.fetchone())


def remove_board(board_name: str) -> bool:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM live_qa_config WHERE board_name = %s", (board_name,))
            return cur.rowcount > 0


# ── Prompt helpers ───────────────────────────────────────────────────────────

def get_prompt_template() -> str:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT prompt_template FROM live_qa_prompt WHERE id = 1")
            row = cur.fetchone()
            return row["prompt_template"] if row else ""


def update_prompt_template(template: str) -> str:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO live_qa_prompt (id, prompt_template, updated_at)
                   VALUES (1, %s, NOW())
                   ON CONFLICT (id) DO UPDATE SET prompt_template = EXCLUDED.prompt_template, updated_at = NOW()
                   RETURNING prompt_template""",
                (template,),
            )
            return cur.fetchone()["prompt_template"]


# ── Parameter helpers ────────────────────────────────────────────────────────

def get_parameters() -> list[dict]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM live_qa_parameters ORDER BY id")
            return [dict(r) for r in cur.fetchall()]


def update_parameter(category: str, is_enabled: bool = None, default_severity: str = None) -> dict | None:
    sets = []
    vals = []
    if is_enabled is not None:
        sets.append("is_enabled = %s")
        vals.append(is_enabled)
    if default_severity is not None:
        sets.append("default_severity = %s")
        vals.append(default_severity)
    if not sets:
        return None
    vals.append(category)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE live_qa_parameters SET {', '.join(sets)} WHERE category = %s RETURNING *",
                vals,
            )
            row = cur.fetchone()
            return dict(row) if row else None


# ── Board → HaloPSA team ID mapping ─────────────────────────────────────────

BOARD_TEAM_IDS: dict[str, int] = {
    "MSP Business - Helpdesk": 13,
    "Support Team": 56,
}

# ── Fetch open tickets from HaloPSA ─────────────────────────────────────────

async def _fetch_open_tickets_for_board(board_name: str) -> list[dict]:
    """Fetch open/in-progress tickets from HaloPSA for a specific board/team."""
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        logger.error("HALO_RESOURCE_URL not configured")
        return []

    team_id = BOARD_TEAM_IDS.get(board_name)
    if not team_id:
        logger.warning(f"No team ID configured for board '{board_name}', skipping")
        return []

    token = await _get_token()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    params = {
        "team_id": team_id,
        "open_only": "true",
        "pageinate": "true",
        "page_size": 100,
        "page_no": 1,
        "order": "dateoccurred",
        "orderdesc": "true",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(f"{base_url}/Tickets", headers=headers, params=params)
        r.raise_for_status()
    except Exception as exc:
        logger.error(f"Failed to fetch tickets for board '{board_name}': {exc}")
        return []

    data = r.json()
    tickets = data.get("tickets", data) if isinstance(data, dict) else data
    return tickets if isinstance(tickets, list) else []


async def _fetch_ticket_actions(ticket_id: int | str) -> list[dict]:
    """Fetch all actions (notes) for a ticket."""
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        return []

    token = await _get_token()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(
                f"{base_url}/Actions",
                headers=headers,
                params={"ticket_id": ticket_id},
            )
        r.raise_for_status()
    except Exception:
        return []

    data = r.json()
    if isinstance(data, list):
        return data
    return data.get("actions", data.get("items", []))


# ── AI analysis ──────────────────────────────────────────────────────────────

# Fields to extract from HaloPSA ticket for the AI prompt
_LIVE_FIELDS = [
    "id", "summary", "details", "client_name", "team", "agent_id",
    "user_name", "status_id", "status", "priority_id", "priority_name",
    "dateoccurred", "dateassigned", "dateclosed", "fixbydate",
    "respondbydate", "first_respond_by_date", "responsedate",
    "resolution", "resolution_notes", "handover_notes",
    "ticket_notes", "notes", "time_entries", "email_thread",
    "nextactivityorappointmentdate", "scheduled_date",
    "follow_up_attempts", "excludefromsla", "sla_first_response_state",
    "onhold", "hasbeenclosed",
]


def _extract_live_fields(ticket: dict) -> dict:
    return {k: ticket.get(k) for k in _LIVE_FIELDS if ticket.get(k) is not None}


def _analyse_ticket(ticket: dict, actions: list, prompt_template: str, enabled_categories: set) -> dict:
    """Run GPT analysis on a single ticket. Returns the parsed result."""
    extracted = _extract_live_fields(ticket)
    if actions:
        extracted["ticket_notes"] = actions

    ticket_json = json.dumps(extracted, indent=2, default=str)
    prompt = prompt_template.replace("{ticket_json}", ticket_json)

    client = _get_openai()
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a precise MSP QA auditor performing real-time ticket compliance checks. Return only valid JSON.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    result = json.loads(response.choices[0].message.content)

    # Filter out disabled categories
    flags = result.get("flags", [])
    if enabled_categories:
        flags = [f for f in flags if f.get("category") in enabled_categories]

    # Run upsell detection using the same prompt as normal ticket QA
    upsell_summary = ""
    if not get_live_qa_global_config().get("upsell_enabled", True):
        return {
            "flags": flags,
            "overall_health": result.get("overall_health", "healthy"),
            "health_summary": result.get("health_summary", ""),
            "upsell_summary": upsell_summary,
        }
    upsell_result = detect_upsell_opportunities(ticket, actions)
    if upsell_result.get("has_opportunities"):
        upsell_summary = upsell_result.get("summary", "")
        for opp in upsell_result.get("upsell_opportunities", []):
            flags.append({
                "category": "upsell_opportunity",
                "severity": "info",
                "title": opp.get("title", "Upsell Opportunity"),
                "detail": opp.get("detail", ""),
                "upsell_type": opp.get("type", ""),
                "confidence": opp.get("confidence", ""),
                "estimated_value": opp.get("estimated_value", ""),
                "urgency": opp.get("urgency", ""),
                "evidence": opp.get("evidence", ""),
            })

    return {
        "flags": flags,
        "overall_health": result.get("overall_health", "healthy"),
        "health_summary": result.get("health_summary", ""),
        "upsell_summary": upsell_summary,
    }


# ── Persist results ──────────────────────────────────────────────────────────

def _save_result(ticket: dict, analysis: dict, status_lookup: dict[int, str] | None = None, board_name: str = None) -> None:
    """Upsert a live QA result into the Redis store (30-min TTL)."""
    flags = analysis.get("flags", [])
    critical = sum(1 for f in flags if f.get("severity") == "critical" and f.get("category") != "upsell_opportunity")
    warning  = sum(1 for f in flags if f.get("severity") == "warning")
    info     = sum(1 for f in flags if f.get("severity") == "info" and f.get("category") != "upsell_opportunity")
    upsell   = sum(1 for f in flags if f.get("category") == "upsell_opportunity")

    ticket_id   = str(ticket.get("id", ""))
    status_name = _get_status_name(ticket.get("status_id"), status_lookup or {})

    # Always use the board we fetched this ticket under — HaloPSA's ticket-level
    # team field is unreliable and can be null or point to the wrong team.
    team = board_name

    record = {
        "ticket_id":      ticket_id,
        "ticket_summary": (ticket.get("summary") or "")[:500],
        "client_name":    ticket.get("client_name"),
        "team":           team,
        "agent_id":       ticket.get("agent_id"),
        "technician":     ticket.get("user_name") or ticket.get("agent_name"),
        "status":         status_name,
        "priority":       ticket.get("priority_name") or str(ticket.get("priority_id", "")),
        "date_occurred":    ticket.get("dateoccurred"),
        "sla_fix_by":       ticket.get("fixbydate"),
        "sla_respond_by":   ticket.get("respondbydate") or ticket.get("first_respond_by_date"),
        "exclude_from_sla": bool(ticket.get("excludefromsla")),
        "flags":                  flags,
        "flag_count":             len(flags) - upsell,
        "critical_count":         critical,
        "warning_count":          warning,
        "info_count":             info,
        "upsell_opportunity_count": upsell,
        "upsell_summary":         analysis.get("upsell_summary", ""),
        "overall_health":         analysis.get("overall_health", "healthy"),
        "health_summary":         analysis.get("health_summary", ""),
        "analysed_at":            datetime.now(timezone.utc).isoformat(),
    }

    store = cache_service.get("live_qa:results_store") or {}
    store[ticket_id] = record
    cache_service.set("live_qa:results_store", store, _RESULTS_TTL)


# ── Redis as primary results store (30-minute TTL) ───────────────────────────
from services import cache_service

_RESULTS_TTL = 1800  # 30 minutes


def _should_stop_analysis() -> bool:
    state = cache_service.get("live_qa:analysis_state") or {}
    return bool(state.get("stop_requested"))


def _clear_boards_results(board_names: set) -> None:
    """Drop cached results for the given boards before re-scanning them."""
    store = cache_service.get("live_qa:results_store") or {}
    cleaned = {tid: r for tid, r in store.items() if r.get("team") not in board_names}
    cache_service.set("live_qa:results_store", cleaned, _RESULTS_TTL)


# ── Load results ─────────────────────────────────────────────────────────────

def load_live_results(board: str = None, health: str = None) -> list[dict]:
    """Return live QA results from Redis, optionally filtered by board / health."""
    store = cache_service.get("live_qa:results_store") or {}
    results = list(store.values())

    if board:
        results = [r for r in results if r.get("team") == board]
    if health:
        results = [r for r in results if r.get("overall_health") == health]

    results.sort(
        key=lambda r: (
            r.get("critical_count") or 0,
            r.get("warning_count") or 0,
            r.get("analysed_at") or "",
        ),
        reverse=True,
    )
    return results[:200]


def get_live_dashboard_stats(board: str = None) -> dict:
    """Aggregate stats for the live QA dashboard, computed from the Redis store."""
    all_results   = load_live_results()
    board_results = [r for r in all_results if not board or r.get("team") == board]

    total = len(board_results)
    if total == 0:
        return {
            "total_tickets": 0, "critical_tickets": 0, "at_risk_tickets": 0,
            "healthy_tickets": 0, "total_flags": 0, "coaching_required_count": 0,
            "upsell_opportunity_count": 0, "flag_category_counts": {},
            "top_flagged_tickets": [],
            "health_distribution": {"critical": 0, "at_risk": 0, "healthy": 0},
            "last_analysis_at": None,
        }

    critical    = sum(1 for r in board_results if r.get("overall_health") == "critical")
    at_risk     = sum(1 for r in board_results if r.get("overall_health") == "at_risk")
    healthy     = sum(1 for r in board_results if r.get("overall_health") == "healthy")
    total_flags   = sum(r.get("flag_count") or 0 for r in board_results)
    upsell_count  = sum(r.get("upsell_opportunity_count") or 0 for r in board_results)
    last_at       = max((r.get("analysed_at") or "" for r in board_results), default=None) or None

    category_counts: dict[str, int] = {}
    for r in board_results:
        for f in (r.get("flags") or []):
            cat = f.get("category", "unknown")
            category_counts[cat] = category_counts.get(cat, 0) + 1

    return {
        "total_tickets":          total,
        "critical_tickets":       critical,
        "at_risk_tickets":        at_risk,
        "healthy_tickets":        healthy,
        "total_flags":            total_flags,
        "coaching_required_count":  0,
        "upsell_opportunity_count": upsell_count,
        "flag_category_counts":   dict(sorted(category_counts.items(), key=lambda x: -x[1])),
        "top_flagged_tickets":    board_results[:10],
        "health_distribution":    {"critical": critical, "at_risk": at_risk, "healthy": healthy},
        "last_analysis_at":       last_at,
    }


# ── Run analysis ─────────────────────────────────────────────────────────────

async def run_live_analysis(board: str = None) -> dict:
    """
    Fetch open tickets for enabled boards, analyse each with GPT, store in Redis.
    If `board` is given, scope the run to that board only.
    """
    all_boards    = get_enabled_boards()
    all_enabled   = [b for b in all_boards if b.get("is_enabled")]
    boards_to_scan = (
        [b for b in all_enabled if b["board_name"] == board] if board else all_enabled
    )

    if not boards_to_scan:
        return {"status": "no_boards_enabled", "analysed": 0}

    prompt_template    = get_prompt_template()
    params             = get_parameters()
    enabled_categories = {p["category"] for p in params if p.get("is_enabled")}
    status_lookup      = await _fetch_status_lookup()

    total_analysed = 0
    total_errors   = 0
    errors         = []

    for board_info in boards_to_scan:
        board_name = board_info["board_name"]
        logger.info(f"Fetching open tickets for board: {board_name}")

        tickets = await _fetch_open_tickets_for_board(board_name)
        logger.info(f"Found {len(tickets)} open tickets for '{board_name}'")

        for ticket in tickets:
            if _should_stop_analysis():
                logger.info("Live analysis stopped by user request")
                return {
                    "status": "stopped",
                    "boards_scanned": len(boards_to_scan),
                    "analysed": total_analysed,
                    "errors": total_errors,
                    "error_details": errors[:10],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            ticket_id = ticket.get("id")
            try:
                actions  = await _fetch_ticket_actions(ticket_id)
                # Run in thread pool so the event loop stays free for other requests
                analysis = await asyncio.to_thread(
                    _analyse_ticket, ticket, actions, prompt_template, enabled_categories
                )
                _save_result(ticket, analysis, status_lookup, board_name=board_name)
                total_analysed += 1
                logger.info(
                    f"Ticket {ticket_id}: {analysis['overall_health']} "
                    f"({len(analysis.get('flags', []))} flags)"
                )
            except Exception as exc:
                total_errors += 1
                errors.append({"ticket_id": str(ticket_id), "error": str(exc)})
                logger.error(f"Failed to analyse ticket {ticket_id}: {exc}")

    return {
        "status": "completed",
        "boards_scanned": len(boards_to_scan),
        "analysed": total_analysed,
        "errors": total_errors,
        "error_details": errors[:10],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def clear_live_results() -> int:
    """Delete all live QA results from Redis. Returns count of deleted records."""
    store = cache_service.get("live_qa:results_store") or {}
    count = len(store)
    cache_service.delete("live_qa:results_store")
    return count
