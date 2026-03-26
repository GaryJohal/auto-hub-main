
"""
ai_audit_service.py
-------------------
Audits support tickets using OpenAI against the quality parameters
defined in data/quality_parameters.json.

The client is instantiated lazily so the service starts cleanly even if
OPENAI_API_KEY is not yet set in the environment.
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

# Fields extracted from each ticket and sent to the AI
TICKET_FIELDS = [
    "id", "summary", "details", "client_name", "team", "agent_id",
    "category_1", "category_2", "category_3", "category_4",
    "priority_id", "impact", "urgency", "impactlevel",
    "responsedate", "respondbydate", "first_respond_by_date", "sla_first_response_state",
    "fixbydate", "dateassigned", "dateoccurred", "excludefromsla",
    "onhold", "matched_kb_id", "nextactivityorappointmentdate",
    "ticket_tags", "oppvalueadjusted", "oppcompanyname", "hasbeenclosed",
    "status_id",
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


def _build_prompt(ticket: dict, parameters: dict) -> str:
    ticket_str = json.dumps(ticket, indent=2)
    params_str = json.dumps(parameters["parameters"], indent=2)

    return f"""You are a Quality Assurance analyst for an MSP called ITBD.
Audit the support ticket below against the 10 QA parameters provided.

RULES:
- Scores must be one of the exact integers listed in scoring_criteria for each parameter.
- If a special_case applies (e.g. excludefromsla=true → P1/P6 N/A, closed ticket → P7 N/A, no credible upsell signal → P10 N/A), set "na": true and "score": null.
- Notes must reference actual field values from the ticket (dates, IDs, text).
- Return ONLY a JSON object — no markdown fences, no explanation.

TICKET:
{ticket_str}

QA PARAMETERS:
{params_str}

Required output format (fill in all 10 parameters plus a summary):
{{
  "summary": "<2-3 sentence audit summary: what the ticket was about, the key quality strengths and the main gaps found>",
  "P1": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P2": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P3": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P4": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P5": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P6": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P7": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P8": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P9": {{"score": <int|null>, "notes": "<string>", "na": <bool>}},
  "P10": {{"score": <int|null>, "notes": "<string>", "na": <bool>}}
}}"""


def _calculate_totals(raw_scores: dict, param_map: dict) -> tuple[int, int, float]:
    total_earned = 0
    max_possible = 0

    for pid, result in raw_scores.items():
        if result.get("na"):
            continue
        param = param_map.get(pid)
        if param:
            total_earned += result.get("score") or 0
            max_possible += param["max_score"]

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
    prompt = _build_prompt(extracted, parameters)

    client = _get_client()
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are a precise MSP QA auditor. Return only valid JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    payload: dict = json.loads(response.choices[0].message.content)

    # Extract the AI-generated summary, then separate it from parameter scores
    audit_summary = payload.pop("summary", "")
    raw_scores = {k: v for k, v in payload.items() if k.startswith("P")}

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
        "summary": audit_summary,
        "scores": detailed_scores,
        "total_score": total_earned,
        "max_score": max_possible,
        "percentage": percentage,
        "grade": grade,
    }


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
