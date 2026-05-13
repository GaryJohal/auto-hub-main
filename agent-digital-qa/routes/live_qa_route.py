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
from pydantic import BaseModel, Field

from services.live_qa_service import (
    clear_live_results,
    get_enabled_boards,
    get_live_dashboard_stats,
    get_live_qa_global_config,
    get_parameters,
    get_prompt_template,
    load_live_results,
    remove_board,
    run_live_analysis,
    set_board_enabled,
    update_live_qa_global_config,
    update_parameter,
    update_prompt_template,
)

logger = logging.getLogger("live_qa")

router = APIRouter(prefix="/live-qa")

# ── Background analysis state — stored in Redis so all workers share it ────
# Falls back to in-process dict if Redis is unavailable

from services import cache_service as _cs

_LOCAL_STATE = {"running": False, "last_result": None, "started_at": None, "stop_requested": False, "board": None}

def _get_state() -> dict:
    s = _cs.get("live_qa:analysis_state")
    return s if s else _LOCAL_STATE

def _set_state(state: dict):
    global _LOCAL_STATE
    _LOCAL_STATE = state
    _cs.set("live_qa:analysis_state", state, ttl=3600)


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


async def _background_analysis(board: str = None):
    """Shared background analysis task — safe to call from any worker."""
    state = _get_state()
    if state["running"]:
        return  # Another worker already running

    new_state = {
        "running": True,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "last_result": None,
        "stop_requested": False,
        "board": board,
    }
    _set_state(new_state)
    try:
        result = await run_live_analysis(board=board)
        new_state["last_result"] = result
    except Exception as exc:
        logger.error(f"Background analysis failed: {exc}")
        new_state["last_result"] = {
            "status": "error",
            "error": str(exc),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        new_state["running"] = False
        new_state["stop_requested"] = False
        _set_state(new_state)


class AnalysisRequest(BaseModel):
    board: Optional[str] = Field(default=None, description="Scope analysis to this board; null = all enabled boards")


@router.post("/analyse")
async def trigger_live_analysis(body: AnalysisRequest = AnalysisRequest()):
    """
    Trigger a live QA analysis run in the background.
    Returns immediately with accepted status. Poll /analyse/status for results.
    Pass { board: "Board Name" } to scope the run to a single board.
    """
    state = _get_state()
    if state["running"]:
        return {
            "status": "already_running",
            "message": "Analysis is already in progress",
            "started_at": state["started_at"],
        }

    # Clear Redis synchronously before spawning the task so any immediate
    # UI fetch after this response returns empty results, not stale data.
    clear_live_results()

    asyncio.create_task(_background_analysis(board=body.board))

    return {
        "status": "accepted",
        "message": "Analysis started in background",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/analyse/stop")
def stop_live_analysis():
    """Signal the running analysis to stop after finishing the current ticket."""
    state = _get_state()
    if not state.get("running"):
        return {"status": "not_running", "message": "No analysis is currently running"}
    state["stop_requested"] = True
    _set_state(state)
    return {"status": "stop_requested", "message": "Stop signal sent. Current ticket will finish before stopping."}


@router.get("/analyse/status")
def get_analysis_status():
    """Return the current analysis run status."""
    state = _get_state()
    return {
        "running": state["running"],
        "started_at": state["started_at"],
        "last_result": state["last_result"],
    }


@router.post("/clear")
def clear_results():
    """Clear all live QA analysis results."""
    count = clear_live_results()
    return {"deleted": count}


def reset_analysis_state_on_startup() -> None:
    """
    Reset the running flag on server startup.
    Background tasks don't survive a process restart, so any stale
    running=True in Redis would permanently block new analysis runs.
    """
    state = _get_state()
    if state.get("running"):
        state["running"] = False
        state["stop_requested"] = False
        state["last_result"] = {
            "status": "interrupted",
            "message": "Previous analysis was interrupted by a server restart.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        _set_state(state)
        logger.info("Stale live QA running state cleared on startup")


# ═══════════════════════════════════════════════════════════════════════════
# Configuration — Global toggles
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/global")
def get_live_global_config():
    """Return global Live QA feature toggles (upsell detection)."""
    return get_live_qa_global_config()


class LiveGlobalConfigRequest(BaseModel):
    upsell_enabled: bool


@router.put("/config/global")
def update_live_global_config(body: LiveGlobalConfigRequest):
    """Update global Live QA feature toggles."""
    return update_live_qa_global_config(body.upsell_enabled)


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



