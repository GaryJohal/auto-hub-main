"""
live_qa_service.py
------------------
Service layer for Live Ticket QA.
Fetches open/in-progress tickets from HaloPSA for enabled boards,
sends each to GPT-4o for real-time compliance analysis, and persists
flag results to the live_qa_results table.
"""

import json
import logging
import os
from datetime import datetime, timezone

from openai import OpenAI

from services.db import get_db
from services.halo_service import _get_token

import httpx

logger = logging.getLogger("live_qa")

_openai_client = None


def _get_openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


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


# ── Upsell Prompt helpers ────────────────────────────────────────────────────

def get_upsell_prompt_template() -> str:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT prompt_template FROM live_qa_upsell_prompt WHERE id = 1")
            row = cur.fetchone()
            return row["prompt_template"] if row else ""


def update_upsell_prompt_template(template: str) -> str:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO live_qa_upsell_prompt (id, prompt_template, updated_at)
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
    """Run GPT-4o analysis on a single ticket. Returns the parsed result."""
    extracted = _extract_live_fields(ticket)
    if actions:
        extracted["ticket_notes"] = actions

    ticket_json = json.dumps(extracted, indent=2, default=str)
    prompt = prompt_template.replace("{ticket_json}", ticket_json)

    client = _get_openai()
    response = client.chat.completions.create(
        model="gpt-4o",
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


# ── Coaching detection ───────────────────────────────────────────────────────

# Coaching-trigger categories: if a ticket has any of these flags at critical
# or warning level, the technician likely needs coaching.
_COACHING_CATEGORIES = {
    "missing_notes", "poor_notes", "missing_resolution", "incorrect_closure",
    "handover_incomplete", "email_compliance", "follow_up_missing",
    "documentation_gap", "lifecycle_violation",
}


def _detect_coaching(flags: list[dict]) -> tuple[bool, list[dict]]:
    """
    Determine if coaching is required based on flag analysis.
    Returns (coaching_required, coaching_reasons).
    Coaching is flagged when:
      • 2+ warning/critical flags in coaching-trigger categories
      • OR 1+ critical flag in coaching-trigger categories
      • OR poor_notes or missing_notes is critical
    """
    coaching_flags = [
        f for f in flags
        if f.get("category") in _COACHING_CATEGORIES
        and f.get("severity") in ("critical", "warning")
    ]

    if not coaching_flags:
        return False, []

    critical_coaching = [f for f in coaching_flags if f.get("severity") == "critical"]

    reasons = []
    coaching_required = False

    if len(critical_coaching) >= 1:
        coaching_required = True
        for f in critical_coaching:
            reasons.append({
                "category": f.get("category"),
                "title": f.get("title"),
                "detail": f.get("detail"),
                "severity": "critical",
                "coaching_type": _coaching_type_for(f.get("category")),
            })

    if len(coaching_flags) >= 2:
        coaching_required = True
        for f in coaching_flags:
            if not any(r.get("category") == f.get("category") and r.get("title") == f.get("title") for r in reasons):
                reasons.append({
                    "category": f.get("category"),
                    "title": f.get("title"),
                    "detail": f.get("detail"),
                    "severity": f.get("severity"),
                    "coaching_type": _coaching_type_for(f.get("category")),
                })

    return coaching_required, reasons


def _coaching_type_for(category: str) -> str:
    """Map flag category to a human-readable coaching type."""
    mapping = {
        "missing_notes": "Documentation Skills",
        "poor_notes": "Note Quality & Professionalism",
        "missing_resolution": "Ticket Resolution Process",
        "incorrect_closure": "Proper Closure Procedure",
        "handover_incomplete": "Handover Communication",
        "email_compliance": "Professional Email Standards",
        "follow_up_missing": "Follow-up Discipline",
        "documentation_gap": "Documentation Completeness",
        "lifecycle_violation": "Ticket Lifecycle Process",
    }
    return mapping.get(category, "General Process Improvement")


# ── Upsell detection (MSP expert) ───────────────────────────────────────────

def _analyse_upsell(ticket: dict, actions: list, upsell_prompt_template: str) -> dict:
    """
    Run GPT-4o upsell analysis on a ticket using the configurable upsell prompt.
    Acts as an MSP industry expert to identify real revenue opportunities.
    """
    if not upsell_prompt_template or not upsell_prompt_template.strip():
        return {"upsell_opportunities": [], "has_opportunities": False, "summary": ""}

    extracted = _extract_live_fields(ticket)
    if actions:
        extracted["ticket_notes"] = actions

    ticket_json = json.dumps(extracted, indent=2, default=str)
    prompt = upsell_prompt_template.replace("{ticket_json}", ticket_json)

    client = _get_openai()
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a senior MSP Sales & Services Strategist. "
                        "Identify REAL upsell and cross-sell opportunities from support tickets. "
                        "Only flag opportunities backed by evidence in the ticket data. "
                        "Return only valid JSON."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        result = json.loads(response.choices[0].message.content)
        return {
            "upsell_opportunities": result.get("upsell_opportunities", []),
            "has_opportunities": result.get("has_opportunities", False),
            "summary": result.get("summary", ""),
        }
    except Exception as exc:
        logger.error(f"Upsell analysis failed: {exc}")
        return {"upsell_opportunities": [], "has_opportunities": False, "summary": ""}


# ── Persist results ──────────────────────────────────────────────────────────

def _save_result(ticket: dict, analysis: dict, coaching_required: bool, coaching_reasons: list, upsell_data: dict) -> None:
    """Upsert a live QA result for a ticket including coaching & upsell data."""
    import psycopg2.extras

    flags = analysis.get("flags", [])
    critical = sum(1 for f in flags if f.get("severity") == "critical")
    warning = sum(1 for f in flags if f.get("severity") == "warning")
    info = sum(1 for f in flags if f.get("severity") == "info")

    upsell_opportunities = upsell_data.get("upsell_opportunities", [])
    upsell_count = len(upsell_opportunities)

    ticket_id = str(ticket.get("id", ""))

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO live_qa_results (
                    ticket_id, ticket_summary, client_name, team,
                    agent_id, technician, status, priority,
                    date_occurred, sla_fix_by, sla_respond_by,
                    flags, flag_count, critical_count, warning_count, info_count,
                    overall_health, health_summary, raw_ticket,
                    coaching_required, coaching_reasons,
                    upsell_opportunities, upsell_count,
                    analysed_at
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s,
                    %s, %s,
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
                    coaching_required   = EXCLUDED.coaching_required,
                    coaching_reasons    = EXCLUDED.coaching_reasons,
                    upsell_opportunities= EXCLUDED.upsell_opportunities,
                    upsell_count        = EXCLUDED.upsell_count,
                    analysed_at         = NOW()
                """,
                (
                    ticket_id,
                    (ticket.get("summary") or "")[:500],
                    ticket.get("client_name"),
                    ticket.get("team"),
                    ticket.get("agent_id"),
                    ticket.get("user_name") or ticket.get("agent_name"),
                    ticket.get("status"),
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
                    coaching_required,
                    psycopg2.extras.Json(coaching_reasons),
                    psycopg2.extras.Json(upsell_opportunities),
                    upsell_count,
                ),
            )


# ── Load results ─────────────────────────────────────────────────────────────

def load_live_results(board: str = None, health: str = None) -> list[dict]:
    """Load all live QA results with optional filters."""
    from decimal import Decimal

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

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM live_qa_results {where} ORDER BY critical_count DESC, warning_count DESC, analysed_at DESC",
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
            return rows


def get_live_dashboard_stats(board: str = None) -> dict:
    """Aggregate stats for the live QA dashboard."""
    results = load_live_results(board=board)

    if not results:
        return {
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

    total = len(results)
    critical = sum(1 for r in results if r["overall_health"] == "critical")
    at_risk = sum(1 for r in results if r["overall_health"] == "at_risk")
    healthy = sum(1 for r in results if r["overall_health"] == "healthy")
    total_flags = sum(r["flag_count"] for r in results)

    # Coaching & upsell counts
    coaching_required_count = sum(1 for r in results if r.get("coaching_required"))
    upsell_opportunity_count = sum(1 for r in results if r.get("upsell_count", 0) > 0)

    # Count by flag category
    category_counts: dict[str, int] = {}
    for r in results:
        for f in (r.get("flags") or []):
            cat = f.get("category", "unknown")
            category_counts[cat] = category_counts.get(cat, 0) + 1

    # Most recent analysis timestamp
    last_at = max((r.get("analysed_at", "") for r in results), default=None)

    return {
        "total_tickets": total,
        "critical_tickets": critical,
        "at_risk_tickets": at_risk,
        "healthy_tickets": healthy,
        "total_flags": total_flags,
        "coaching_required_count": coaching_required_count,
        "upsell_opportunity_count": upsell_opportunity_count,
        "flag_category_counts": dict(sorted(category_counts.items(), key=lambda x: -x[1])),
        "top_flagged_tickets": results[:10],
        "health_distribution": {"critical": critical, "at_risk": at_risk, "healthy": healthy},
        "last_analysis_at": last_at,
    }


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
    upsell_prompt_template = get_upsell_prompt_template()
    params = get_parameters()
    enabled_categories = {p["category"] for p in params if p.get("is_enabled")}

    total_analysed = 0
    total_errors = 0
    total_coaching = 0
    total_upsells = 0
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

                # Detect coaching needs from flags
                coaching_required, coaching_reasons = _detect_coaching(analysis.get("flags", []))
                if coaching_required:
                    total_coaching += 1

                # Run upsell opportunity analysis
                upsell_data = _analyse_upsell(ticket, actions, upsell_prompt_template)
                if upsell_data.get("has_opportunities"):
                    total_upsells += 1

                # Save result with coaching + upsell data
                _save_result(ticket, analysis, coaching_required, coaching_reasons, upsell_data)
                total_analysed += 1

                logger.info(
                    f"Ticket {ticket_id}: {analysis['overall_health']} "
                    f"({len(analysis.get('flags', []))} flags, "
                    f"coaching={coaching_required}, "
                    f"upsells={len(upsell_data.get('upsell_opportunities', []))})"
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
        "coaching_flagged": total_coaching,
        "upsell_flagged": total_upsells,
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
