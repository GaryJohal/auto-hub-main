"""
agents_service.py
-----------------
Loads agents.json once and provides a fast id → agent lookup.
The file is large (~1.3 MB) so we cache the map in memory on first access.
"""

import json
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
AGENTS_FILE = os.path.join(DATA_DIR, "agents.json")

_agents_map: dict[int, dict] | None = None


def _load() -> dict[int, dict]:
    global _agents_map
    if _agents_map is not None:
        return _agents_map

    with open(AGENTS_FILE, "r", encoding="utf-8", errors="replace") as f:
        agents = json.load(f)

    _agents_map = {a["id"]: a for a in agents if isinstance(a.get("id"), int)}
    return _agents_map


def get_agent_name(agent_id: int | None) -> str:
    """Return display name for an agent_id, e.g. 'Aakanksha Bhatt'."""
    if agent_id is None:
        return "Unknown"

    agents = _load()
    agent = agents.get(int(agent_id))

    if not agent:
        return f"Agent #{agent_id}"

    name = agent.get("name", "").strip()
    if name and name.lower() != "unassigned":
        return name

    # fallback: construct from firstname + surname
    first = agent.get("firstname", "").strip()
    last = agent.get("surname", "").strip()
    full = f"{first} {last}".strip()
    return full if full else f"Agent #{agent_id}"


def get_agent(agent_id: int | None) -> dict | None:
    """Return the full agent record or None."""
    if agent_id is None:
        return None
    return _load().get(int(agent_id))


def get_all_agents() -> list[dict]:
    """Return lightweight agent list (id, name, jobtitle, initials)."""
    agents = _load()
    result = []
    for agent in agents.values():
        if not agent.get("is_agent"):
            continue
        result.append({
            "id": agent["id"],
            "name": agent.get("name", ""),
            "jobtitle": agent.get("jobtitle", ""),
            "initials": agent.get("initials", ""),
            "colour": agent.get("colour", "#888888"),
        })
    return sorted(result, key=lambda a: a["name"])
