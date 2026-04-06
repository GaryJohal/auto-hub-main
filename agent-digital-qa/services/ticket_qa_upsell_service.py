"""
ticket_qa_upsell_service.py
----------------------------
Service layer for Ticket QA upsell prompt management and
coaching/upsell detection during closed-ticket audits.

COST OPTIMIZATION:
- Set OPENAI_MODEL env var to control the model (default: gpt-4o)
- Use OPENAI_MODEL=gpt-4o-mini for ~30x cost reduction with good quality
"""

import json
import logging
import os

from openai import OpenAI
from services.db import get_db

logger = logging.getLogger("ticket_qa_upsell")

# Default model - can be overridden via env var for cost savings
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

_openai_client = None


def _get_openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


# ── Upsell Prompt CRUD ──────────────────────────────────────────────────────

def get_upsell_prompt_template() -> str:
    """Fetch the current upsell prompt template from ticket_qa_upsell_prompt."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT prompt_template FROM ticket_qa_upsell_prompt WHERE id = 1")
            row = cur.fetchone()
            return row["prompt_template"] if row else ""


def update_upsell_prompt_template(template: str) -> str:
    """Update the upsell prompt template."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO ticket_qa_upsell_prompt (id, prompt_template, updated_at)
                   VALUES (1, %s, NOW())
                   ON CONFLICT (id) DO UPDATE SET prompt_template = EXCLUDED.prompt_template, updated_at = NOW()
                   RETURNING prompt_template""",
                (template,),
            )
            return cur.fetchone()["prompt_template"]


# ── Coaching Config CRUD ─────────────────────────────────────────────────────

def get_coaching_config() -> dict:
    """Fetch the current coaching configuration from ticket_qa_coaching_config."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT coaching_threshold, critical_params, min_zero_params FROM ticket_qa_coaching_config WHERE id = 1")
            row = cur.fetchone()
            if row:
                return {
                    "coaching_threshold": float(row["coaching_threshold"]),
                    "critical_params": list(row["critical_params"]),
                    "min_zero_params": int(row["min_zero_params"]),
                }
            return {"coaching_threshold": 50.0, "critical_params": ["P3", "P5", "P17"], "min_zero_params": 3}


def update_coaching_config(coaching_threshold: float, critical_params: list[str], min_zero_params: int) -> dict:
    """Update the coaching configuration."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO ticket_qa_coaching_config (id, coaching_threshold, critical_params, min_zero_params, updated_at)
                   VALUES (1, %s, %s, %s, NOW())
                   ON CONFLICT (id) DO UPDATE
                     SET coaching_threshold = EXCLUDED.coaching_threshold,
                         critical_params    = EXCLUDED.critical_params,
                         min_zero_params    = EXCLUDED.min_zero_params,
                         updated_at         = NOW()
                   RETURNING coaching_threshold, critical_params, min_zero_params""",
                (coaching_threshold, critical_params, min_zero_params),
            )
            row = cur.fetchone()
            return {
                "coaching_threshold": float(row["coaching_threshold"]),
                "critical_params": list(row["critical_params"]),
                "min_zero_params": int(row["min_zero_params"]),
            }


# ── Coaching detection (rule-based from audit scores) ────────────────────────

# Coaching-trigger parameters: if a ticket scores poorly on these, coaching is needed
_COACHING_PARAMS = {
    "P1",   # Ticket Triage – Correct categorisation
    "P3",   # Resolution Notes Quality
    "P4",   # Internal Notes Quality
    "P5",   # Customer Communication
    "P6",   # Email Thread Quality
    "P10",  # Time Entry Compliance
    "P15",  # Handover Notes
    "P16",  # Email compliance
    "P17",  # Ticket Closure
}


def detect_coaching_from_audit(audit: dict) -> tuple[bool, list[dict]]:
    """
    Determine if coaching is required based on audit scores.
    Returns (coaching_required, coaching_reasons).

    Thresholds are loaded from the database (ticket_qa_coaching_config).

    Triggers:
      • Overall score below coaching_threshold (default 50%)
      • min_zero_params+ parameters scored at 0
      • Any critical parameter scored 0
    """
    config = get_coaching_config()
    threshold = config["coaching_threshold"]
    critical_param_ids = set(config["critical_params"])
    min_zeros = config["min_zero_params"]

    scores = audit.get("scores", {})
    percentage = audit.get("percentage", 100)

    reasons = []
    zero_scores = []
    critical_zeros = []

    for pid in _COACHING_PARAMS:
        param_data = scores.get(pid)
        if not param_data or param_data.get("na"):
            continue
        score = param_data.get("score")
        max_score = param_data.get("max_score", 5)
        if score is not None and score == 0:
            zero_scores.append({
                "parameter": pid,
                "name": param_data.get("parameter_name", pid),
                "notes": param_data.get("notes", ""),
            })
            if pid in critical_param_ids:
                critical_zeros.append({
                    "parameter": pid,
                    "name": param_data.get("parameter_name", pid),
                    "notes": param_data.get("notes", ""),
                })

    coaching_required = False

    # Trigger 1: Overall score below threshold
    if percentage < threshold:
        coaching_required = True
        reasons.append({
            "trigger": "low_overall_score",
            "title": f"Overall score critically low ({percentage}%)",
            "detail": f"The technician scored below {threshold}% overall, indicating significant gaps in multiple areas.",
            "severity": "critical",
            "coaching_type": "General Process Improvement",
        })

    # Trigger 2: Critical parameters scored 0
    for z in critical_zeros:
        coaching_required = True
        reasons.append({
            "trigger": "critical_parameter_zero",
            "title": f"{z['name']} scored 0",
            "detail": z["notes"],
            "severity": "critical",
            "coaching_type": _coaching_type_for_param(z["parameter"]),
        })

    # Trigger 3: min_zero_params+ parameters scored 0
    if len(zero_scores) >= min_zeros and not coaching_required:
        coaching_required = True
        for z in zero_scores:
            if not any(r.get("title", "").startswith(z["name"]) for r in reasons):
                reasons.append({
                    "trigger": "multiple_zeros",
                    "title": f"{z['name']} scored 0",
                    "detail": z["notes"],
                    "severity": "warning",
                    "coaching_type": _coaching_type_for_param(z["parameter"]),
                })

    return coaching_required, reasons


def _coaching_type_for_param(param_id: str) -> str:
    """Map parameter ID to coaching type."""
    mapping = {
        "P1": "Ticket Triage & Categorisation",
        "P3": "Resolution Documentation",
        "P4": "Internal Notes Quality",
        "P5": "Customer Communication",
        "P6": "Email Thread Quality",
        "P10": "Time Entry Compliance",
        "P15": "Handover Communication",
        "P16": "Email Compliance Standards",
        "P17": "Proper Ticket Closure",
    }
    return mapping.get(param_id, "General Process Improvement")


# ── Upsell detection (AI-driven using configurable prompt) ───────────────────

# Fields to extract from ticket for upsell analysis
_UPSELL_FIELDS = [
    "id", "summary", "details", "client_name", "team", "agent_id",
    "user_name", "status_id", "status", "priority_id", "priority_name",
    "dateoccurred", "dateassigned", "dateclosed", "fixbydate",
    "respondbydate", "first_respond_by_date", "responsedate",
    "resolution", "resolution_notes", "handover_notes",
    "ticket_notes", "notes", "time_entries", "email_thread",
    "category_1", "category_2", "category_3", "category_4",
    # Additional fields from audit data
    "ticket_title", "ticket_summary", "technician", "recommendations",
    "areas_of_improvement", "strengths", "opportunities", "sentiment_summary",
]


def _extract_upsell_fields(ticket: dict) -> dict:
    return {k: ticket.get(k) for k in _UPSELL_FIELDS if ticket.get(k) is not None}


def build_ticket_from_audit(audit: dict) -> dict:
    """
    Build a pseudo-ticket from audit data for upsell analysis.
    This allows AI analysis even when full ticket data is unavailable.
    """
    return {
        "id": audit.get("ticket_id"),
        "summary": audit.get("ticket_title", ""),
        "details": audit.get("ticket_summary", ""),
        "client_name": audit.get("client_name", ""),
        "team": audit.get("team", ""),
        "agent_id": audit.get("agent_id"),
        "technician": audit.get("technician", ""),
        "ticket_title": audit.get("ticket_title", ""),
        "ticket_summary": audit.get("ticket_summary", ""),
        # Include AI audit findings — rich context for upsell detection
        "recommendations": audit.get("recommendations", []),
        "areas_of_improvement": audit.get("areas_of_improvement", []),
        "strengths": audit.get("strengths", []),
        "opportunities": audit.get("opportunities", []),
        "sentiment_summary": audit.get("sentiment_summary", {}),
        "action_items": audit.get("action_items", []),
        "grade": audit.get("grade", ""),
        "percentage": audit.get("percentage", 0),
    }


def detect_upsell_opportunities(ticket: dict, actions: list = None) -> dict:
    """
    Run GPT-4o upsell analysis on a closed ticket using the configurable prompt.
    Returns {"upsell_opportunities": [...], "has_opportunities": bool, "summary": str}
    """
    upsell_prompt_template = get_upsell_prompt_template()
    if not upsell_prompt_template or not upsell_prompt_template.strip():
        return {"upsell_opportunities": [], "has_opportunities": False, "summary": ""}

    extracted = _extract_upsell_fields(ticket)
    if actions:
        extracted["ticket_notes"] = actions

    ticket_json = json.dumps(extracted, indent=2, default=str)
    prompt = upsell_prompt_template.replace("{ticket_json}", ticket_json)

    client = _get_openai()
    try:
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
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
