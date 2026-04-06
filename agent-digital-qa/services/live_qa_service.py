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

import json
import logging
import os
from datetime import datetime, timezone
from threading import Lock

from openai import OpenAI

from services.db import get_db
from services.halo_service import _get_token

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


# ── Fetch open tickets from HaloPSA ─────────────────────────────────────────

async def _fetch_open_tickets_for_board(board_name: str) -> list[dict]:
    """Fetch open/in-progress tickets from HaloPSA for a specific board/team."""
    base_url = os.getenv("HALO_RESOURCE_URL", "").rstrip("/")
    if not base_url:
        logger.error("HALO_RESOURCE_URL not configured")
        return []

    token = await _get_token()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    # HaloPSA ticket search — open tickets for the specified team
    # status_id: 1=New, 2=In Progress, 18=Awaiting Client, etc.
    # We fetch non-closed tickets (open_only=true)
    params = {
        "team": board_name,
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

    return {
        "flags": flags,
        "overall_health": result.get("overall_health", "healthy"),
        "health_summary": result.get("health_summary", ""),
    }


# ── Persist results ──────────────────────────────────────────────────────────

def _save_result(ticket: dict, analysis: dict, status_lookup: dict[int, str] | None = None) -> None:
    """Upsert a live QA result for a ticket."""
    import psycopg2.extras

    flags = analysis.get("flags", [])
    critical = sum(1 for f in flags if f.get("severity") == "critical")
    warning = sum(1 for f in flags if f.get("severity") == "warning")
    info = sum(1 for f in flags if f.get("severity") == "info")

    ticket_id = str(ticket.get("id", ""))

    # Get status name from status_id using the lookup
    status_lookup = status_lookup or {}
    status_name = _get_status_name(ticket.get("status_id"), status_lookup)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO live_qa_results (
                    ticket_id, ticket_summary, client_name, team,
                    agent_id, technician, status, priority,
                    date_occurred, sla_fix_by, sla_respond_by,
                    flags, flag_count, critical_count, warning_count, info_count,
                    overall_health, health_summary, raw_ticket,
                    analysed_at
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s,
                    NOW()
                )
                ON CONFLICT (ticket_id) DO UPDATE SET
                    ticket_summary      = EXCLUDED.ticket_summary,
                    client_name         = EXCLUDED.client_name,
                    team                = EXCLUDED.team,
                    agent_id            = EXCLUDED.agent_id,
                    technician          = EXCLUDED.technician,
                    status              = EXCLUDED.status,
                    priority            = EXCLUDED.priority,
                    date_occurred       = EXCLUDED.date_occurred,
                    sla_fix_by          = EXCLUDED.sla_fix_by,
                    sla_respond_by      = EXCLUDED.sla_respond_by,
                    flags               = EXCLUDED.flags,
                    flag_count          = EXCLUDED.flag_count,
                    critical_count      = EXCLUDED.critical_count,
                    warning_count       = EXCLUDED.warning_count,
                    info_count          = EXCLUDED.info_count,
                    overall_health      = EXCLUDED.overall_health,
                    health_summary      = EXCLUDED.health_summary,
                    raw_ticket          = EXCLUDED.raw_ticket,
                    analysed_at         = NOW()
                """,
                (
                    ticket_id,
                    (ticket.get("summary") or "")[:500],
                    ticket.get("client_name"),
                    ticket.get("team"),
                    ticket.get("agent_id"),
                    ticket.get("user_name") or ticket.get("agent_name"),
                    status_name,  # Use the resolved status name
                    ticket.get("priority_name") or str(ticket.get("priority_id", "")),
                    ticket.get("dateoccurred"),
                    ticket.get("fixbydate"),
                    ticket.get("respondbydate") or ticket.get("first_respond_by_date"),
                    psycopg2.extras.Json(flags),
                    len(flags),
                    critical,
                    warning,
                    info,
                    analysis.get("overall_health", "healthy"),
                    analysis.get("health_summary", ""),
                    psycopg2.extras.Json(_extract_live_fields(ticket)),
                ),
            )

    # Invalidate cache after write
    invalidate_cache()


# ── In-memory cache for fast reads ───────────────────────────────────────────
import time as _time
_cache: dict = {}
_cache_lock = Lock()
_CACHE_TTL = 10  # seconds - cache results for 10 seconds


def _get_cached(key: str):
    """Get a cached value if still valid."""
    with _cache_lock:
        entry = _cache.get(key)
        if entry and (_time.time() - entry["ts"]) < _CACHE_TTL:
            return entry["data"]
    return None


def _set_cached(key: str, data):
    """Set a cached value."""
    with _cache_lock:
        _cache[key] = {"data": data, "ts": _time.time()}


def invalidate_cache():
    """Clear the cache (call after writes)."""
    global _cache
    with _cache_lock:
        _cache = {}


# ── Load results ─────────────────────────────────────────────────────────────

def load_live_results(board: str = None, health: str = None) -> list[dict]:
    """Load live QA results with optional filters. Uses caching for speed."""
    cache_key = f"tickets:{board}:{health}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    clauses = []
    vals = []
    if board:
        clauses.append("team = %s")
        vals.append(board)
    if health:
        clauses.append("overall_health = %s")
        vals.append(health)

    where = ""
    if clauses:
        where = "WHERE " + " AND ".join(clauses)

    # Only select needed columns - exclude heavy raw_ticket for list view
    columns = """
        id, ticket_id, ticket_summary, client_name, team,
        agent_id, technician, status, priority,
        date_occurred, sla_fix_by, sla_respond_by,
        flags, flag_count, critical_count, warning_count, info_count,
        overall_health, health_summary, analysed_at,
        coaching_required, coaching_reasons, has_upsell, upsell_opportunities, upsell_count
    """

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {columns} FROM live_qa_results {where} ORDER BY critical_count DESC, warning_count DESC, analysed_at DESC LIMIT 200",
                vals,
            )
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                if d.get("analysed_at"):
                    d["analysed_at"] = d["analysed_at"].isoformat()
                if d.get("date_occurred"):
                    d["date_occurred"] = d["date_occurred"].isoformat()
                if d.get("sla_fix_by"):
                    d["sla_fix_by"] = d["sla_fix_by"].isoformat()
                if d.get("sla_respond_by"):
                    d["sla_respond_by"] = d["sla_respond_by"].isoformat()
                rows.append(d)

    _set_cached(cache_key, rows)
    return rows


def get_live_dashboard_stats(board: str = None) -> dict:
    """
    Aggregate stats for the live QA dashboard.
    Uses database-level aggregation for speed.
    """
    cache_key = f"stats:{board}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    where_clause = ""
    vals = []
    if board:
        where_clause = "WHERE team = %s"
        vals = [board]

    with get_db() as conn:
        with conn.cursor() as cur:
            # Fast aggregate query
            cur.execute(
                f"""
                SELECT
                    COUNT(*) as total,
                    COUNT(*) FILTER (WHERE overall_health = 'critical') as critical,
                    COUNT(*) FILTER (WHERE overall_health = 'at_risk') as at_risk,
                    COUNT(*) FILTER (WHERE overall_health = 'healthy') as healthy,
                    COALESCE(SUM(flag_count), 0) as total_flags,
                    MAX(analysed_at) as last_analysis_at
                FROM live_qa_results
                {where_clause}
                """,
                vals,
            )
            row = cur.fetchone()
            total = row["total"] or 0
            critical = row["critical"] or 0
            at_risk = row["at_risk"] or 0
            healthy = row["healthy"] or 0
            total_flags = int(row["total_flags"] or 0)
            last_at = row["last_analysis_at"].isoformat() if row["last_analysis_at"] else None

    if total == 0:
        result = {
            "total_tickets": 0,
            "critical_tickets": 0,
            "at_risk_tickets": 0,
            "healthy_tickets": 0,
            "total_flags": 0,
            "coaching_required_count": 0,
            "upsell_opportunity_count": 0,
            "flag_category_counts": {},
            "top_flagged_tickets": [],
            "health_distribution": {"critical": 0, "at_risk": 0, "healthy": 0},
            "last_analysis_at": None,
        }
        _set_cached(cache_key, result)
        return result

    # Get top 10 flagged tickets (lightweight query)
    top_tickets = load_live_results(board=board)[:10]

    # Count flags by category from top tickets (fast since we limit to cached results)
    category_counts: dict[str, int] = {}
    for t in top_tickets:
        for f in (t.get("flags") or []):
            cat = f.get("category", "unknown")
            category_counts[cat] = category_counts.get(cat, 0) + 1

    result = {
        "total_tickets": total,
        "critical_tickets": critical,
        "at_risk_tickets": at_risk,
        "healthy_tickets": healthy,
        "total_flags": total_flags,
        "coaching_required_count": 0,
        "upsell_opportunity_count": 0,
        "flag_category_counts": dict(sorted(category_counts.items(), key=lambda x: -x[1])),
        "top_flagged_tickets": top_tickets,
        "health_distribution": {"critical": critical, "at_risk": at_risk, "healthy": healthy},
        "last_analysis_at": last_at,
    }
    _set_cached(cache_key, result)
    return result


# ── Run analysis ─────────────────────────────────────────────────────────────

async def run_live_analysis() -> dict:
    """
    Main entry point: fetch open tickets for all enabled boards,
    analyse each with GPT-4o, and persist results.
    Returns summary stats.
    """
    boards = get_enabled_boards()
    enabled_boards = [b for b in boards if b.get("is_enabled")]

    if not enabled_boards:
        return {"status": "no_boards_enabled", "analysed": 0}

    prompt_template = get_prompt_template()
    params = get_parameters()
    enabled_categories = {p["category"] for p in params if p.get("is_enabled")}

    # Fetch status lookup once for all tickets
    status_lookup = await _fetch_status_lookup()

    total_analysed = 0
    total_errors = 0
    errors = []

    for board in enabled_boards:
        board_name = board["board_name"]
        logger.info(f"Fetching open tickets for board: {board_name}")

        tickets = await _fetch_open_tickets_for_board(board_name)
        logger.info(f"Found {len(tickets)} open tickets for '{board_name}'")

        for ticket in tickets:
            ticket_id = ticket.get("id")
            try:
                # Fetch ticket actions/notes
                actions = await _fetch_ticket_actions(ticket_id)

                # Run QA compliance analysis
                analysis = _analyse_ticket(ticket, actions, prompt_template, enabled_categories)

                # Save result with status lookup (no coaching/upsell — that's in Ticket QA)
                _save_result(ticket, analysis, status_lookup)
                total_analysed += 1

                logger.info(
                    f"Ticket {ticket_id}: {analysis['overall_health']} "
                    f"({len(analysis.get('flags', []))} flags)"
                )
            except Exception as exc:
                total_errors += 1
                errors.append({"ticket_id": str(ticket_id), "error": str(exc)})
                logger.error(f"Failed to analyse ticket {ticket_id}: {exc}")

    # Clean up stale results — remove tickets that are no longer open
    _cleanup_stale_results(enabled_boards)

    return {
        "status": "completed",
        "boards_scanned": len(enabled_boards),
        "analysed": total_analysed,
        "errors": total_errors,
        "error_details": errors[:10],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _cleanup_stale_results(enabled_boards: list[dict]) -> None:
    """Remove live QA results for boards that are no longer enabled."""
    enabled_names = {b["board_name"] for b in enabled_boards}
    with get_db() as conn:
        with conn.cursor() as cur:
            if enabled_names:
                placeholders = ", ".join(["%s"] * len(enabled_names))
                cur.execute(
                    f"DELETE FROM live_qa_results WHERE team NOT IN ({placeholders})",
                    list(enabled_names),
                )


def clear_live_results() -> int:
    """Delete all live QA results. Returns count of deleted rows."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM live_qa_results")
            return cur.rowcount
