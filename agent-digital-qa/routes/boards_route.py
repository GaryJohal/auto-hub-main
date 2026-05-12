from fastapi import APIRouter, HTTPException
from urllib.parse import unquote

from services.agents_service import get_agent, get_agent_name
from services.storage_service import get_boards_summary, get_board_stats, get_board_engineer_summaries

router = APIRouter(prefix="/boards")


@router.get("")
def list_boards():
    """All boards with aggregate stats — one SQL GROUP BY, no full table scan."""
    return get_boards_summary()


@router.get("/{board_name}")
def get_board_detail(board_name: str):
    """Board header stats + per-engineer summaries. Audit rows are fetched separately via /dashboard/audits."""
    board_name = unquote(board_name).strip()

    stats = get_board_stats(team=board_name)
    if stats is None:
        raise HTTPException(status_code=404, detail=f"Board '{board_name}' not found or has no audits")

    engineer_rows = get_board_engineer_summaries(team=board_name)

    engineers = []
    for row in engineer_rows:
        agent_id = row["agent_id"]
        label    = row["label"]

        # Resolve raw agent_id strings to human-readable names
        if label == str(agent_id) and agent_id is not None:
            resolved = get_agent_name(agent_id)
            if resolved:
                label = resolved

        entry = {
            "label":              label,
            "agent_id":           agent_id,
            "total_audits":       row["total_audits"],
            "average_score":      row["average_score"],
            "grade_distribution": row["grade_distribution"],
        }

        meta = get_agent(agent_id) if agent_id is not None else None
        if meta:
            entry["jobtitle"] = meta.get("jobtitle", "")
            entry["initials"]  = meta.get("initials", "")
            entry["colour"]    = meta.get("colour", "#888888")

        engineers.append(entry)

    return {
        "board_name":       board_name,
        "total_audits":     stats["total_audits"],
        "average_score":    stats["average_score"],
        "grade_distribution": stats["grade_distribution"],
        "engineers":        engineers,
    }
