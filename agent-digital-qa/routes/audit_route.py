from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.ai_audit_service import audit_single_webhook_ticket
from services.audit_service import audit_ticket, get_audit_parameters
from fastapi import Query as QueryParam

from services.storage_service import load_audits_page, get_audit_by_id

router = APIRouter(prefix="/audits")


class TicketAuditRequest(BaseModel):
    ticket_id: str
    title: str
    description: str
    resolution: Optional[str] = None
    response_time_minutes: Optional[int] = None
    technician: Optional[str] = None
    customer_rating: Optional[int] = None  # 1–5
    notes: Optional[str] = None


@router.get("/parameters")
def list_parameters():
    """Return the pre-defined audit parameters with their weights."""
    return get_audit_parameters()


@router.post("/ticket")
def run_ticket_audit(body: TicketAuditRequest):
    """Submit ticket data and receive a full QA audit result."""
    return audit_ticket(body.model_dump())


@router.get("")
def list_audits(
    page:  int = QueryParam(default=1, ge=1),
    limit: int = QueryParam(default=10, ge=1, le=100),
):
    """Return paginated audit results ordered by date descending."""
    return load_audits_page(page=page, limit=limit)


@router.get("/{audit_id}")
def get_audit(audit_id: str):
    """Return a single audit result by ID."""
    audit = get_audit_by_id(audit_id)
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")
    return audit


class RawTicketAuditRequest(BaseModel):
    ticket: dict[str, Any]
    actions: Optional[list[dict[str, Any]]] = None


@router.post("/ticket-raw")
def run_raw_ticket_audit(body: RawTicketAuditRequest):
    """
    Submit a raw ticket object (and optional actions) directly to the AI auditor.
    Useful for testing without a live HaloPSA connection.
    """
    return audit_single_webhook_ticket(body.ticket, body.actions or [])
