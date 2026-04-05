"""
ticket_qa_settings_route.py
----------------------------
API endpoints for Ticket QA settings — upsell prompt management.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.ticket_qa_upsell_service import (
    get_upsell_prompt_template,
    update_upsell_prompt_template,
)

router = APIRouter(prefix="/ticket-qa")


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
