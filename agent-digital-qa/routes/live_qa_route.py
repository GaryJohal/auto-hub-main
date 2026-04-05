"""
live_qa_route.py
----------------
API endpoints for the Live Tickets QA feature.
Provides configuration management, trigger analysis, and result retrieval.
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from services.live_qa_service import (
    clear_live_results,
    get_enabled_boards,
    get_live_dashboard_stats,
    get_parameters,
    get_prompt_template,
    load_live_results,
    remove_board,
    run_live_analysis,
    set_board_enabled,
    update_parameter,
    update_prompt_template,
)

router = APIRouter(prefix="/live-qa")


# ═══════════════════════════════════════════════════════════════════════════
# Dashboard & Results
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/dashboard")
def live_qa_dashboard(board: Optional[str] = Query(default=None)):
    """Return aggregate stats for the live QA dashboard."""
    return get_live_dashboard_stats(board=board)


@router.get("/tickets")
def live_qa_tickets(
    board: Optional[str] = Query(default=None),
    health: Optional[str] = Query(default=None),
):
    """Return all live QA ticket analysis results with optional filters."""
    return load_live_results(board=board, health=health)


@router.post("/analyse")
async def trigger_live_analysis():
    """
    Trigger a live QA analysis run:
    1. Fetch open tickets from HaloPSA for all enabled boards
    2. Send each to GPT-4o for real-time compliance analysis
    3. Persist flags and health status to the database
    """
    result = await run_live_analysis()
    return result


@router.post("/clear")
def clear_results():
    """Clear all live QA analysis results."""
    count = clear_live_results()
    return {"deleted": count}


# ═══════════════════════════════════════════════════════════════════════════
# Configuration — Boards
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/boards")
def get_boards_config():
    """Return all configured boards and their enabled status."""
    return get_enabled_boards()


class BoardConfigRequest(BaseModel):
    board_name: str
    is_enabled: bool = True


@router.post("/config/boards")
def upsert_board_config(body: BoardConfigRequest):
    """Add or update a board's live QA enabled status."""
    return set_board_enabled(body.board_name, body.is_enabled)


@router.delete("/config/boards/{board_name}")
def delete_board_config(board_name: str):
    """Remove a board from live QA configuration."""
    from urllib.parse import unquote
    board_name = unquote(board_name)
    removed = remove_board(board_name)
    if not removed:
        raise HTTPException(status_code=404, detail=f"Board '{board_name}' not found")
    return {"deleted": True, "board_name": board_name}


# ═══════════════════════════════════════════════════════════════════════════
# Configuration — Parameters (flag categories)
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/parameters")
def get_live_parameters():
    """Return all live QA flag parameter categories."""
    return get_parameters()


class ParameterUpdateRequest(BaseModel):
    is_enabled: Optional[bool] = None
    default_severity: Optional[str] = None


@router.put("/config/parameters/{category}")
def update_live_parameter(category: str, body: ParameterUpdateRequest):
    """Update a flag category's enabled state or default severity."""
    if body.default_severity and body.default_severity not in ("critical", "warning", "info"):
        raise HTTPException(status_code=400, detail="severity must be critical, warning, or info")
    result = update_parameter(category, is_enabled=body.is_enabled, default_severity=body.default_severity)
    if not result:
        raise HTTPException(status_code=404, detail=f"Category '{category}' not found")
    return result


# ═══════════════════════════════════════════════════════════════════════════
# Configuration — Prompt Template
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/prompt")
def get_live_prompt():
    """Return the current live QA analysis prompt template."""
    return {"prompt_template": get_prompt_template()}


class PromptUpdateRequest(BaseModel):
    prompt_template: str


@router.put("/config/prompt")
def update_live_prompt(body: PromptUpdateRequest):
    """Update the live QA analysis prompt template."""
    if not body.prompt_template.strip():
        raise HTTPException(status_code=400, detail="Prompt template cannot be empty")
    if "{ticket_json}" not in body.prompt_template:
        raise HTTPException(
            status_code=400,
            detail="Prompt template must contain {ticket_json} placeholder",
        )
    updated = update_prompt_template(body.prompt_template)
    return {"prompt_template": updated}
