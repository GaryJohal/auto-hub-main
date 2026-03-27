import json
import os

_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
DATA_FILE = os.path.join(_DATA_DIR, "audits.json")
HALO_TICKETS_FILE = os.path.join(_DATA_DIR, "halo_tickets.json")


def load_audits() -> list:
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r") as f:
        return json.load(f)


def save_audits(audits: list) -> None:
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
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
