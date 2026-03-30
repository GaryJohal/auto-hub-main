import json
import os

_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

DATA_FILE                = os.path.join(_DATA_DIR, "ticket_audits.json")
SERVICE_CALL_AUDITS_FILE = os.path.join(_DATA_DIR, "service_call_audits.json")
HALO_TICKETS_FILE        = os.path.join(_DATA_DIR, "halo_tickets.json")
SERVICE_CALL_SCORE_FILE  = os.path.join(_DATA_DIR, "servicecall_score.json")


def load_audits() -> list:
    """Return ticket QA audit entries from the root audits.json."""
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r") as f:
        return json.load(f)


def save_audits(audits: list) -> None:
    with open(DATA_FILE, "w") as f:
        json.dump(audits, f, indent=2)


def load_halo_tickets() -> list:
    os.makedirs(_DATA_DIR, exist_ok=True)
    if not os.path.exists(HALO_TICKETS_FILE):
        return []
    with open(HALO_TICKETS_FILE, "r") as f:
        return json.load(f)


def save_halo_tickets(tickets: list) -> None:
    os.makedirs(_DATA_DIR, exist_ok=True)
    with open(HALO_TICKETS_FILE, "w") as f:
        json.dump(tickets, f, indent=2)


def load_service_call_score() -> dict | None:
    if not os.path.exists(SERVICE_CALL_SCORE_FILE):
        return None
    with open(SERVICE_CALL_SCORE_FILE, "r") as f:
        return json.load(f)


def load_service_call_audits() -> list:
    """Return service-call audit entries from agent-digital-qa/data/audits.json."""
    if not os.path.exists(SERVICE_CALL_AUDITS_FILE):
        return []
    with open(SERVICE_CALL_AUDITS_FILE, "r") as f:
        return json.load(f)
