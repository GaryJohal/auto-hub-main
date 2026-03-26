from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from services.ai_audit_service import run_batch_audit

router = APIRouter(prefix="/batch-audit")

MAX_BATCH = 50


class BatchAuditRequest(BaseModel):
    count: Optional[int] = 10


@router.post("")
def trigger_batch_audit(body: BatchAuditRequest = None):
    """
    Audit the first N tickets from ticket.json using AI.
    Results are scored against quality_parameters.json and saved locally.
    Defaults to 10 tickets. Maximum 50 per request.
    """
    count = (body.count if body else 10) or 10
    return run_batch_audit(count=min(count, MAX_BATCH))
