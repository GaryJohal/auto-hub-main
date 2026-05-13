"""
ticket_qa_settings_route.py
----------------------------
API endpoints for Ticket QA settings — boards, global toggles, upsell prompt, coaching config.
"""

from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.ticket_qa_board_service import (
    get_ticket_qa_boards,
    get_ticket_qa_global_config,
    set_ticket_qa_board_enabled,
    update_ticket_qa_global_config,
)
from services.ticket_qa_upsell_service import (
    get_coaching_config,
    get_upsell_prompt_template,
    update_coaching_config,
    update_upsell_prompt_template,
)

router = APIRouter(prefix="/ticket-qa")


# ═══════════════════════════════════════════════════════════════════════════
# Board Whitelist
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/boards")
def get_boards():
    """Return the fixed board whitelist with their enabled/disabled state."""
    return get_ticket_qa_boards()


class BoardToggleRequest(BaseModel):
    is_enabled: bool


@router.put("/config/boards/{board_name}")
def toggle_board(board_name: str, body: BoardToggleRequest):
    """Enable or disable a board in the Ticket QA whitelist."""
    from urllib.parse import unquote
    board_name = unquote(board_name)
    try:
        return set_ticket_qa_board_enabled(board_name, body.is_enabled)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ═══════════════════════════════════════════════════════════════════════════
# Global Config (auto-audit + upsell toggles)
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/global")
def get_global_config():
    """Return global Ticket QA feature toggles."""
    return get_ticket_qa_global_config()


class GlobalConfigRequest(BaseModel):
    auto_audit_enabled: bool
    upsell_enabled: bool


@router.put("/config/global")
def update_global_config(body: GlobalConfigRequest):
    """Update global Ticket QA feature toggles."""
    return update_ticket_qa_global_config(body.auto_audit_enabled, body.upsell_enabled)


# ═══════════════════════════════════════════════════════════════════════════
# Upsell Prompt Template
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/upsell-prompt")
def get_upsell_prompt():
    """Return the current upsell opportunity prompt template for Ticket QA."""
    return {"prompt_template": get_upsell_prompt_template()}


class PromptUpdateRequest(BaseModel):
    prompt_template: str


@router.put("/config/upsell-prompt")
def update_upsell_prompt(body: PromptUpdateRequest):
    """Update the upsell opportunity prompt template for Ticket QA."""
    if not body.prompt_template.strip():
        raise HTTPException(status_code=400, detail="Prompt template cannot be empty")
    if "{ticket_json}" not in body.prompt_template:
        raise HTTPException(
            status_code=400,
            detail="Prompt template must contain {ticket_json} placeholder",
        )
    updated = update_upsell_prompt_template(body.prompt_template)
    return {"prompt_template": updated}


# ═══════════════════════════════════════════════════════════════════════════
# Coaching Configuration (thresholds)
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/config/coaching")
def get_coaching():
    """Return the current coaching detection configuration."""
    return get_coaching_config()


class CoachingConfigRequest(BaseModel):
    coaching_threshold: float
    critical_params: List[str]
    min_zero_params: int


@router.put("/config/coaching")
def update_coaching(body: CoachingConfigRequest):
    """Update the coaching detection configuration."""
    if body.coaching_threshold < 0 or body.coaching_threshold > 100:
        raise HTTPException(status_code=400, detail="Coaching threshold must be between 0 and 100")
    if body.min_zero_params < 1:
        raise HTTPException(status_code=400, detail="Minimum zero parameters must be at least 1")
    if not body.critical_params:
        raise HTTPException(status_code=400, detail="At least one critical parameter is required")
    return update_coaching_config(body.coaching_threshold, body.critical_params, body.min_zero_params)
