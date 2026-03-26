from fastapi import APIRouter, HTTPException
from urllib.parse import unquote

from services.agents_service import get_agent, get_agent_name, get_all_agents
from services.storage_service import load_audits

router = APIRouter(prefix="/boards")


def _grade_distribution(audits: list) -> dict:
    dist = {"Excellent": 0, "Good": 0, "Fair": 0, "Poor": 0, "Critical": 0}
    for a in audits:
        grade = a.get("grade", "")
        if grade in dist:
            dist[grade] += 1
    return dist


def _avg(values: list) -> float:
    return round(sum(values) / len(values), 1) if values else 0.0


@router.get("")
def list_boards():
    """Return all boards (teams) with aggregate stats from audited tickets."""
    audits = load_audits()

    boards: dict = {}
    for audit in audits:
        team = (audit.get("team") or "Unassigned").strip()
        if not team:
            team = "Unassigned"
        if team not in boards:
            boards[team] = []
        boards[team].append(audit)

    result = []
    for team, team_audits in sorted(boards.items()):
        scores = [a["percentage"] for a in team_audits if a.get("percentage") is not None]
        result.append({
            "board_name": team,
            "total_audits": len(team_audits),
            "average_score": _avg(scores),
            "grade_distribution": _grade_distribution(team_audits),
        })

    return result


@router.get("/{board_name}")
def get_board_detail(board_name: str):
    """Return engineer-wise breakdown for a specific board."""
    board_name = unquote(board_name).strip()
    audits = load_audits()

    board_audits = [
        a for a in audits
        if (a.get("team") or "Unassigned").strip() == board_name
    ]

    if not board_audits:
        raise HTTPException(status_code=404, detail=f"Board '{board_name}' not found or has no audits")

    # Group by engineer — resolve agent_id to real name via agents.json
    engineers: dict = {}
    for audit in board_audits:
        agent_id = audit.get("agent_id")
        technician = audit.get("technician")

        # Prefer technician field (manual audits), then resolve agent_id from agents.json
        if technician and technician not in ("Unknown", "", None):
            label = technician
            agent_meta = None
        elif agent_id is not None:
            agent_meta = get_agent(agent_id)
            label = get_agent_name(agent_id)
        else:
            label = "Unknown"
            agent_meta = None

        key = label
        if key not in engineers:
            engineers[key] = {"audits": [], "agent_meta": agent_meta}
        engineers[key]["audits"].append(audit)

    engineers_list = []
    for label, data in sorted(engineers.items()):
        eng_audits = data["audits"]
        meta = data["agent_meta"]
        scores = [a["percentage"] for a in eng_audits if a.get("percentage") is not None]

        engineer_entry = {
            "label": label,
            "total_audits": len(eng_audits),
            "average_score": _avg(scores),
            "grade_distribution": _grade_distribution(eng_audits),
            "audits": sorted(eng_audits, key=lambda x: x.get("audited_at", ""), reverse=True),
        }

        if meta:
            engineer_entry["jobtitle"] = meta.get("jobtitle", "")
            engineer_entry["initials"] = meta.get("initials", "")
            engineer_entry["colour"] = meta.get("colour", "#888888")

        engineers_list.append(engineer_entry)

    # Sort engineers by average score descending
    engineers_list.sort(key=lambda e: e["average_score"], reverse=True)

    board_scores = [a["percentage"] for a in board_audits if a.get("percentage") is not None]

    return {
        "board_name": board_name,
        "total_audits": len(board_audits),
        "average_score": _avg(board_scores),
        "grade_distribution": _grade_distribution(board_audits),
        "engineers": engineers_list,
    }
