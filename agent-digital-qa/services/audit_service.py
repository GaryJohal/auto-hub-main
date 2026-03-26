import uuid
from datetime import datetime, timezone

from services.storage_service import load_audits, save_audits

# Pre-defined audit parameters for ticket quality assessment
AUDIT_PARAMETERS = {
    "resolution_quality": {
        "name": "Resolution Quality",
        "max_score": 25,
        "description": "Was the ticket resolved correctly and completely?",
    },
    "response_time": {
        "name": "Response Time",
        "max_score": 20,
        "description": "Was the response within acceptable SLA timeframes?",
    },
    "communication_quality": {
        "name": "Communication Quality",
        "max_score": 20,
        "description": "Were communications clear, professional and empathetic?",
    },
    "documentation": {
        "name": "Documentation",
        "max_score": 20,
        "description": "Was the ticket documented with sufficient detail?",
    },
    "customer_satisfaction": {
        "name": "Customer Satisfaction",
        "max_score": 15,
        "description": "Did the customer express satisfaction with the resolution?",
    },
}


def _score_resolution_quality(ticket: dict) -> dict:
    resolution = ticket.get("resolution", "")
    score = 0
    notes = []

    if resolution and len(resolution) > 100:
        score += 15
        notes.append("Detailed resolution provided")
    elif resolution and len(resolution) > 20:
        score += 10
        notes.append("Resolution provided but could be more detailed")
    else:
        notes.append("Resolution is missing or insufficient")

    if ticket.get("title") and ticket.get("description"):
        score += 10
        notes.append("Ticket has both title and description")
    elif ticket.get("description"):
        score += 5

    return {"score": min(score, 25), "notes": "; ".join(notes)}


def _score_response_time(ticket: dict) -> dict:
    response_time = ticket.get("response_time_minutes")

    if response_time is None:
        return {"score": 10, "notes": "Response time not recorded — partial credit awarded"}

    response_time = int(response_time)
    if response_time <= 30:
        return {"score": 20, "notes": f"Excellent: responded in {response_time} min (≤30 min SLA)"}
    elif response_time <= 60:
        return {"score": 16, "notes": f"Good: responded in {response_time} min (≤60 min SLA)"}
    elif response_time <= 120:
        return {"score": 10, "notes": f"Acceptable: responded in {response_time} min (≤2 hr SLA)"}
    elif response_time <= 480:
        return {"score": 5, "notes": f"Slow: responded in {response_time} min (≤8 hr SLA)"}
    else:
        return {"score": 0, "notes": f"SLA breach: responded in {response_time} min (>8 hrs)"}


def _score_communication_quality(ticket: dict) -> dict:
    description = ticket.get("description", "")
    notes_field = ticket.get("notes", "")
    combined = f"{description} {notes_field}".lower()
    score = 10
    feedback = []

    professional_keywords = ["please", "thank", "apolog", "assist", "resolv", "follow up", "let me know", "happy to"]
    if any(w in combined for w in professional_keywords):
        score += 5
        feedback.append("Professional language detected")

    if len(combined.strip()) > 150:
        score += 5
        feedback.append("Good level of detail in communications")

    return {"score": min(score, 20), "notes": "; ".join(feedback) if feedback else "Standard communication"}


def _score_documentation(ticket: dict) -> dict:
    required_fields = ["ticket_id", "title", "description", "resolution", "technician"]
    filled = [f for f in required_fields if ticket.get(f)]
    score = round((len(filled) / len(required_fields)) * 20)

    missing = [f for f in required_fields if not ticket.get(f)]
    if missing:
        notes = f"Missing fields: {', '.join(missing)}"
    else:
        notes = "All required fields documented"

    return {"score": score, "notes": notes}


def _score_customer_satisfaction(ticket: dict) -> dict:
    rating = ticket.get("customer_rating")

    if rating is None:
        return {"score": 8, "notes": "No customer rating provided — partial credit awarded"}

    rating = max(1, min(5, int(rating)))
    score_map = {1: 0, 2: 4, 3: 8, 4: 12, 5: 15}
    label_map = {1: "Very Unsatisfied", 2: "Unsatisfied", 3: "Neutral", 4: "Satisfied", 5: "Very Satisfied"}

    return {
        "score": score_map[rating],
        "notes": f"Customer rating: {rating}/5 — {label_map[rating]}",
    }


def audit_ticket(ticket: dict) -> dict:
    """Run a full QA audit on a ticket and persist the result to local JSON storage."""
    raw_scores = {
        "resolution_quality": _score_resolution_quality(ticket),
        "response_time": _score_response_time(ticket),
        "communication_quality": _score_communication_quality(ticket),
        "documentation": _score_documentation(ticket),
        "customer_satisfaction": _score_customer_satisfaction(ticket),
    }

    total_score = sum(v["score"] for v in raw_scores.values())
    max_score = sum(p["max_score"] for p in AUDIT_PARAMETERS.values())
    percentage = round((total_score / max_score) * 100, 1)

    if percentage >= 90:
        grade = "Excellent"
    elif percentage >= 75:
        grade = "Good"
    elif percentage >= 50:
        grade = "Needs Improvement"
    else:
        grade = "Poor"

    audit_result = {
        "audit_id": str(uuid.uuid4()),
        "ticket_id": ticket.get("ticket_id", "UNKNOWN"),
        "ticket_title": ticket.get("title", "Untitled"),
        "technician": ticket.get("technician", "Unknown"),
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "scores": {
            key: {
                "parameter_name": AUDIT_PARAMETERS[key]["name"],
                "score": val["score"],
                "max_score": AUDIT_PARAMETERS[key]["max_score"],
                "notes": val["notes"],
            }
            for key, val in raw_scores.items()
        },
        "total_score": total_score,
        "max_score": max_score,
        "percentage": percentage,
        "grade": grade,
    }

    audits = load_audits()
    audits.append(audit_result)
    save_audits(audits)

    return audit_result


def get_audit_parameters() -> dict:
    return AUDIT_PARAMETERS
