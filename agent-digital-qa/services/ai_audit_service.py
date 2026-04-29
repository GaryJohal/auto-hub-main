
"""
ai_audit_service.py
-------------------
Audits support tickets using OpenAI against the quality parameters
defined in data/quality_parameters.json.

The client is instantiated lazily so the service starts cleanly even if
OPENAI_API_KEY is not yet set in the environment.

COST OPTIMIZATION:
- Set OPENAI_MODEL env var to control the model (default: gpt-4o)
- Use OPENAI_MODEL=gpt-4o-mini for ~30x cost reduction with good quality
- Set AI_AUDIT_BATCH_SIZE to analyze multiple tickets per call (experimental)
"""

import json
import os
import uuid
from datetime import datetime, timezone

from openai import OpenAI

from services.storage_service import load_audits, save_audits

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
TICKET_FILE = os.path.join(DATA_DIR, "ticket.json")
PARAMS_FILE = os.path.join(DATA_DIR, "quality_parameters.json")
AGENTS_FILE = os.path.join(DATA_DIR, "agents.json")

# Default model - can be overridden via env var for cost savings
# gpt-4.1-mini is significantly cheaper than gpt-4o with good quality for most QA tasks
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

# Fields extracted from each ticket and sent to the AI
# Optimized: only extract fields that are actually used for scoring
TICKET_FIELDS = [
    # Identity & basics
    "id", "summary", "details", "client_name", "team", "agent_id", "technician",
    # Status & lifecycle
    "status_id", "status_history", "hasbeenclosed", "onhold", "dateoccurred",
    "dateassigned", "dateclosed",
    # Resolution & documentation
    "resolution", "resolution_notes", "handover_notes",
    # Notes & activity
    "ticket_notes", "notes",
    # Time entries
    "time_entries",
    # Email thread
    "email_thread",
    # Scheduling
    "nextactivityorappointmentdate", "scheduled_date", "appointment_date",
    # Response timing
    "responsedate", "respondbydate", "first_respond_by_date",
    # Follow-ups
    "follow_up_attempts",
    # SLA
    "fixbydate", "excludefromsla", "sla_first_response_state",
]

_openai_client = None


def _get_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


def _load_parameters() -> dict:
    with open(PARAMS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_agent_lookup() -> dict:
    """Returns a dict mapping agent_id (int) -> agent name (str)."""
    try:
        with open(AGENTS_FILE, "r", encoding="utf-8") as f:
            agents = json.load(f)
        return {a["id"]: a["name"] for a in agents if "id" in a and "name" in a}
    except Exception:
        return {}


def _load_tickets(count: int) -> list:
    with open(TICKET_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("tickets", [])[:count]


def _extract_fields(ticket: dict) -> dict:
    return {k: ticket.get(k) for k in TICKET_FIELDS}


def _build_scoring_prompt(ticket: dict, parameters: dict) -> str:
    ticket_str = json.dumps(ticket, indent=2)
    params_str = json.dumps(parameters["parameters"], indent=2)

    return f"""You are a Quality Assurance analyst for an MSP called ITBD.
Audit the support ticket below against the QA parameters provided.

RULES:
- Score each parameter out of its max_score. Use null score and "na": true if the parameter genuinely cannot be assessed from the available ticket data.
- If a parameter is not applicable to this ticket type (e.g. no email thread exists → P6/P16 N/A, ticket not closed → P3/P17 N/A, no handover occurred → P15 N/A), set "na": true and "score": null.
- Notes must reference actual field values from the ticket (dates, IDs, text).
- Return ONLY a JSON object — no markdown fences, no explanation.

TICKET:
{ticket_str}

QA PARAMETERS:
{params_str}

Required output format (fill in all 17 parameters):
{{
  "P1": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P2": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P3": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P4": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P5": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P6": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P7": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P8": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P9": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P10": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P11": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P12": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P13": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P14": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P15": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P16": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P17": {{"score": <int|null>, "notes": "<string>", "na": <bool>}}
}}"""


def _build_insights_prompt(ticket: dict) -> str:
    ticket_str = json.dumps(ticket, indent=2)

    return f"""You are a Quality Assurance analyst for an MSP called ITBD.
Analyse the support ticket below and produce a structured insights report.
Return ONLY a JSON object — no markdown fences, no explanation.

TICKET:
{ticket_str}

Required output format:
{{
  "ticket_summary": "<3-5 sentence narrative of what happened in this ticket: the issue reported, steps taken by the technician, and the resolution>",
  "strengths": [
    "<specific strength observed, referencing actual ticket data>"
  ],
  "opportunities": [
    "<specific opportunity for improvement, referencing actual ticket data>"
  ],
  "areas_of_improvement": [
    "<concrete area where the technician or process fell short, with evidence from the ticket>"
  ],
  "recommendations": [
    "<actionable AI recommendation to address each gap or opportunity>"
  ],
  "sentiment_summary": {{
    "overall": "<Positive|Neutral|Negative>",
    "client_sentiment": "<Positive|Neutral|Negative>",
    "technician_sentiment": "<Positive|Neutral|Negative>",
    "notable_moments": [
      {{
        "source": "<client|technician>",
        "observation": "<what was observed and in which note/action>"
      }}
    ]
  }},
  "action_items": [
    {{
      "owner": "<technician|client|team>",
      "action": "<what needs to be done>",
      "due_date_mentioned": "<date string or null>"
    }}
  ]
}}"""


def _calculate_totals(raw_scores: dict, param_map: dict) -> tuple[int, int, float]:
    total_earned = 0
    max_possible = 0

    for pid, result in raw_scores.items():
        param = param_map.get(pid)
        if param:
            max_possible += param["max_score"]
            if result.get("na"):
                # Benefit of the doubt: N/A parameters receive full marks
                total_earned += param["max_score"]
            else:
                total_earned += result.get("score") or 0

    if max_possible == 0:
        return 0, 0, 0.0

    percentage = round((total_earned / max_possible) * 100, 1)
    return total_earned, max_possible, percentage


def _get_grade(percentage: float) -> str:
    if percentage >= 90:
        return "Excellent"
    elif percentage >= 75:
        return "Good"
    elif percentage >= 60:
        return "Fair"
    elif percentage >= 40:
        return "Poor"
    else:
        return "Critical"


def _audit_single(ticket: dict, parameters: dict, param_map: dict, agent_lookup: dict = None) -> dict:
    extracted = _extract_fields(ticket)
    client = _get_client()

    # ── Call 1: QA parameter scoring ────────────────────────────────────────
    scoring_prompt = _build_scoring_prompt(extracted, parameters)
    scoring_response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {"role": "system", "content": "You are a precise MSP QA auditor. Return only valid JSON."},
            {"role": "user", "content": scoring_prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )
    scoring_payload: dict = json.loads(scoring_response.choices[0].message.content)
    raw_scores = {k: v for k, v in scoring_payload.items() if k.startswith("P")}

    # ── Call 2: Insights (summary, strengths, sentiment, action items) ───────
    insights_prompt = _build_insights_prompt(extracted)
    insights_response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {"role": "system", "content": "You are a precise MSP QA analyst. Return only valid JSON."},
            {"role": "user", "content": insights_prompt},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    insights: dict = json.loads(insights_response.choices[0].message.content)

    # ── Aggregate scores ─────────────────────────────────────────────────────
    total_earned, max_possible, percentage = _calculate_totals(raw_scores, param_map)
    grade = _get_grade(percentage)

    detailed_scores = {
        pid: {
            "parameter_name": param_map[pid]["name"],
            "score": result.get("score"),
            "max_score": param_map[pid]["max_score"],
            "notes": result.get("notes", ""),
            "na": result.get("na", False),
        }
        for pid, result in raw_scores.items()
        if pid in param_map
    }

    agent_id = ticket.get("agent_id")
    if agent_lookup and agent_id and agent_id in agent_lookup:
        technician = agent_lookup[agent_id]
    else:
        technician = "Unknown"

    return {
        "audit_id": str(uuid.uuid4()),
        "source": "ai",
        "audit_type": "ticket",
        "ticket_id": str(ticket.get("id", "UNKNOWN")),
        "ticket_title": (ticket.get("summary") or "")[:120],
        "client_name": ticket.get("client_name", "Unknown"),
        "team": ticket.get("team", ""),
        "agent_id": agent_id,
        "technician": technician,
        "audited_at": datetime.now(timezone.utc).isoformat(),
        # ── Insights from Call 2 ──
        "ticket_summary": insights.get("ticket_summary", ""),
        "strengths": insights.get("strengths", []),
        "opportunities": insights.get("opportunities", []),
        "areas_of_improvement": insights.get("areas_of_improvement", []),
        "recommendations": insights.get("recommendations", []),
        "sentiment_summary": insights.get("sentiment_summary", {}),
        "action_items": insights.get("action_items", []),
        # ── Scores from Call 1 ──
        "scores": detailed_scores,
        "total_score": total_earned,
        "max_score": max_possible,
        "percentage": percentage,
        "grade": grade,
    }


def audit_single_webhook_ticket(ticket: dict, actions: list | None = None) -> dict:
    """
    Audit a single ticket received via webhook.
    ticket  - full HaloPSA ticket object fetched from the API
    actions - list of HaloPSA action (note) objects for this ticket
    """
    parameters = _load_parameters()
    param_map = {p["id"]: p for p in parameters["parameters"]}
    agent_lookup = _load_agent_lookup()

    # Attach actions as ticket_notes so the AI prompt has full note context
    if actions:
        ticket = {**ticket, "ticket_notes": actions}

    result = _audit_single(ticket, parameters, param_map, agent_lookup)

    current = load_audits()
    save_audits(current + [result])

    return result


def run_batch_audit(count: int = 10) -> dict:
    """
    Audit tickets one by one from ticket.json against quality_parameters.json.
    Each ticket is sent to OpenAI individually and saved to audits.json immediately
    after completion — so partial batches are preserved if a later ticket fails.
    Tickets already present in audits.json are skipped.
    """
    parameters = _load_parameters()
    param_map = {p["id"]: p for p in parameters["parameters"]}
    tickets = _load_tickets(count)
    agent_lookup = _load_agent_lookup()

    already_audited = {a["ticket_id"] for a in load_audits()}

    results = []
    errors = []

    for ticket in tickets:
        ticket_id = str(ticket.get("id", ""))

        if ticket_id in already_audited:
            errors.append({"ticket_id": ticket_id, "error": "Already audited — skipped"})
            continue

        # --- one OpenAI request per ticket ---
        try:
            result = _audit_single(ticket, parameters, param_map, agent_lookup)
        except Exception as exc:
            errors.append({"ticket_id": ticket_id, "error": str(exc)})
            continue

        # Persist immediately so progress is never lost on subsequent failures
        current = load_audits()
        save_audits(current + [result])
        already_audited.add(ticket_id)
        results.append(result)

    return {
        "requested": count,
        "audited": len(results),
        "skipped": len([e for e in errors if "skipped" in e.get("error", "")]),
        "failed": len([e for e in errors if "skipped" not in e.get("error", "")]),
        "errors": errors,
        "results": results,
    }
