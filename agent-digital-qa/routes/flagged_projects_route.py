from fastapi import APIRouter, HTTPException

from services.storage_service import load_flagged_audits

router = APIRouter(prefix="/flagged-projects")


@router.get("")
def list_flagged_projects():
    """Return all audits flagged for project escalation, newest first."""
    return load_flagged_audits()


@router.get("/{audit_id}")
def get_flagged_project(audit_id: str):
    """Return a single flagged audit by ID."""
    for audit in load_flagged_audits():
        if audit.get("audit_id") == audit_id:
            return audit
    raise HTTPException(status_code=404, detail="Flagged audit not found")
