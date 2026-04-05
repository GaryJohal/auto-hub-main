"""
live_qa_route.py
----------------
API endpoints for the Live Tickets QA feature.
Provides configuration management, trigger analysis, and result retrieval.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from services.live_qa_service import (
    clear_live_results,
    get_enabled_boards,
    get_live_dashboard_stats,
    get_parameters,
    get_prompt_template,
    get_upsell_prompt_template,
    load_live_results,
    remove_board,
    run_live_analysis,
    set_board_enabled,
    update_parameter,
    update_prompt_template,
    update_upsell_prompt_template,
)

logger = logging.getLogger("live_qa")

router = APIRouter(prefix="/live-qa")

# ── Background analysis state ──────────────────────────────────────────────
_analysis_state = {
    "running": False,
    "last_result": None,
    "started_at": None,
}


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
    Trigger a live QA analysis run in the background.
    Returns immediately with accepted status. Poll /analyse/status for results.
    """
    if _analysis_state["running"]:
        return {
            "status": "already_running",
            "message": "Analysis is already in progress",
            "started_at": _analysis_state["started_at"],
        }

    _analysis_state["running"] = True
    _analysis_state["started_at"] = datetime.now(timezone.utc).isoformat()
    _analysis_state["last_result"] = None

    async def _run():
        try:
            result = await run_live_analysis()
            _analysis_state["last_result"] = result
        except Exception as exc:
            logger.error(f"Background analysis failed: {exc}")
            _analysis_state["last_result"] = {
                "status": "error",
                "error": str(exc),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        finally:
            _analysis_state["running"] = False

    asyncio.create_task(_run())

    return {
        "status": "accepted",
        "message": "Analysis started in background",
        "started_at": _analysis_state["started_at"],
    }


@router.get("/analyse/status")
def get_analysis_status():
    """Return the current analysis run status."""
    return {
        "running": _analysis_state["running"],
        "started_at": _analysis_state["started_at"],
        "last_result": _analysis_state["last_result"],
    }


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


# ═══════════════════════════════════════════════════════════════════════════
# Configuration — Upsell Prompt Template
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/upsell-prompt")
def get_upsell_prompt():
    """Return the current upsell opportunity prompt template."""
    return {"prompt_template": get_upsell_prompt_template()}


@router.put("/config/upsell-prompt")
def update_upsell_prompt(body: PromptUpdateRequest):
    """Update the upsell opportunity prompt template."""
    if not body.prompt_template.strip():
        raise HTTPException(status_code=400, detail="Prompt template cannot be empty")
    if "{ticket_json}" not in body.prompt_template:
        raise HTTPException(
            status_code=400,
            detail="Prompt template must contain {ticket_json} placeholder",
        )
    updated = update_upsell_prompt_template(body.prompt_template)
    return {"prompt_template": updated}
