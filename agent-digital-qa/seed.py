"""
seed.py
-------
One-time script to audit all tickets in data/ticket.json and write results
to data/audits.json.  Run from the agent-digital-qa directory:

    python seed.py

Requires OPENAI_API_KEY — loaded automatically from .env if present.

COST OPTIMIZATION:
- Uses gpt-4.1-mini by default for cost efficiency
- Set OPENAI_MODEL env var to override
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Default model - can be overridden via env var
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

# Load .env from the same directory as this script
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip())

try:
    from openai import OpenAI
except ImportError:
    sys.exit("openai package not found. Run: pip install openai")

DATA_DIR = Path(__file__).parent / "data"
TICKET_FILE  = DATA_DIR / "ticket.json"
PARAMS_FILE  = DATA_DIR / "quality_parameters.json"
AUDITS_FILE  = DATA_DIR / "audits.json"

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


def load_json(path: Path) -> any:
    with open(path, encoding="utf-8", errors="replace") as f:
        return json.load(f)


def save_json(path: Path, data: any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def build_prompt(ticket: dict, parameters: dict) -> str:
    ticket_str = json.dumps({k: ticket.get(k) for k in TICKET_FIELDS}, indent=2)
    params_str = json.dumps(parameters["parameters"], indent=2)
    return f"""You are a Quality Assurance analyst for an MSP called ITBD.
Audit the support ticket below against the 10 QA parameters provided.

RULES:
- Scores must be one of the exact integers listed in scoring_criteria for each parameter.
- If a special_case applies (e.g. excludefromsla=true -> P1/P6 N/A, closed ticket -> P7 N/A, no credible upsell signal -> P10 N/A), set "na": true and "score": null.
- Notes must reference actual field values from the ticket (dates, IDs, text).
- Return ONLY a JSON object — no markdown fences, no explanation.

TICKET:
{ticket_str}

QA PARAMETERS:
{params_str}

Required output format:
{{
  "summary": [
    "<bullet point 1: what the ticket was about and overall quality level>",
    "<bullet point 2: key quality strength observed in this ticket>",
    "<bullet point 3: main quality gap or concern found>"
  ],
  "recommendations": [
    "<actionable recommendation 1 to improve quality for this ticket/technician>",
    "<actionable recommendation 2>",
    "<actionable recommendation 3>"
  ],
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


def calculate_totals(raw_scores: dict, param_map: dict):
    earned, possible = 0, 0
    for pid, result in raw_scores.items():
        if result.get("na"):
            continue
        p = param_map.get(pid)
        if p:
            earned   += result.get("score") or 0
            possible += p["max_score"]
    pct = round((earned / possible) * 100, 1) if possible else 0.0
    return earned, possible, pct


def grade(pct: float) -> str:
    if pct >= 90: return "Excellent"
    if pct >= 75: return "Good"
    if pct >= 60: return "Fair"
    if pct >= 40: return "Poor"
    return "Critical"


def audit_ticket(ticket: dict, parameters: dict, param_map: dict, client: OpenAI) -> dict:
    prompt = build_prompt(ticket, parameters)
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {"role": "system", "content": "You are a precise MSP QA auditor. Return only valid JSON."},
            {"role": "user",   "content": prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )
    payload = json.loads(response.choices[0].message.content)
    audit_summary = payload.pop("summary", [])
    audit_recommendations = payload.pop("recommendations", [])
    raw_scores = {k: v for k, v in payload.items() if k.startswith("P")}

    earned, possible, pct = calculate_totals(raw_scores, param_map)

    scores = {
        pid: {
            "parameter_name": param_map[pid]["name"],
            "score": res.get("score"),
            "max_score": param_map[pid]["max_score"],
            "notes": res.get("notes", ""),
            "na": res.get("na", False),
        }
        for pid, res in raw_scores.items()
        if pid in param_map
    }

    return {
        "audit_id":    str(uuid.uuid4()),
        "source":      "ai",
        "audit_type":  "ticket",
        "ticket_id":   str(ticket.get("id", "UNKNOWN")),
        "ticket_title": (ticket.get("summary") or "")[:120],
        "client_name": ticket.get("client_name", "Unknown"),
        "team":        ticket.get("team", ""),
        "agent_id":    ticket.get("agent_id"),
        "audited_at":  datetime.now(timezone.utc).isoformat(),
        "summary":        audit_summary,
        "recommendations": audit_recommendations,
        "scores":         scores,
        "total_score": earned,
        "max_score":   possible,
        "percentage":  pct,
        "grade":       grade(pct),
    }


def main():
    parser = argparse.ArgumentParser(description="Audit tickets via OpenAI and write results to audits.json")
    parser.add_argument("--force", action="store_true", help="Re-audit all tickets, ignoring existing results")
    args = parser.parse_args()

    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        sys.exit("OPENAI_API_KEY is not set. Add it to .env or export it.")

    client     = OpenAI(api_key=api_key)
    parameters = load_json(PARAMS_FILE)
    param_map  = {p["id"]: p for p in parameters["parameters"]}
    tickets    = load_json(TICKET_FILE).get("tickets", [])

    # Load existing audits and skip already-done tickets (unless --force)
    existing     = [] if args.force else (load_json(AUDITS_FILE) if AUDITS_FILE.exists() else [])
    already_done = {a["ticket_id"] for a in existing}
    to_audit     = [t for t in tickets if str(t.get("id", "")) not in already_done]

    print(f"Tickets total: {len(tickets)} | Already audited: {len(already_done)} | To audit: {len(to_audit)}\n")

    if not to_audit:
        print("All tickets already audited. Nothing to do.")
        return

    saved = list(existing)
    errors = []

    for i, ticket in enumerate(to_audit, 1):
        ticket_id = str(ticket.get("id", ""))
        title     = (ticket.get("summary") or "")[:60]
        print(f"[{i:02d}/{len(to_audit)}] Auditing #{ticket_id} — {title}...")
        try:
            result = audit_ticket(ticket, parameters, param_map, client)
            saved.append(result)
            save_json(AUDITS_FILE, saved)          # persist after every ticket
            print(f"         Score: {result['percentage']}% ({result['grade']})")
        except Exception as exc:
            print(f"         FAILED: {exc}")
            errors.append({"ticket_id": ticket_id, "error": str(exc)})

    print(f"\nDone. Audited: {len(saved) - len(existing)} | Failed: {len(errors)}")
    if errors:
        print("Failures:")
        for e in errors:
            print(f"  #{e['ticket_id']}: {e['error']}")


if __name__ == "__main__":
    main()
