"""
router.py
=========
FastAPI router — drop into your existing app.

Mount in your main app:
    from app.routers.report_runner import router as report_runner_router
    app.include_router(report_runner_router)

Endpoints
---------
POST /reports/{client_id}/run
    Accepts a date range, creates a report_run row (status='running') and
    returns immediately.  No more gateway timeouts.

    Response (202 Accepted):
        {
            "run_id":    "<uuid>",
            "client_id": "<uuid>",
            "status":    "running",
            "period":    {"start_date": "...", "end_date": "..."},
            "message":   "Report is being processed. Poll /status/<run_id> for results."
        }

GET /reports/status/{run_id}
    Poll this endpoint until status != 'running'.
    Returns the run row + results once completed.

GET /reports/{client_id}/latest
    Returns the most recent completed run for a client (unchanged).
"""

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, Field
from .service import get_latest_run
from .report_runner import run_report, get_run_status
from .ai_analysis import analyze_client_report
router = APIRouter(prefix="/reports", tags=["Reports"])


class RunReportRequest(BaseModel):
    start_date: str = Field(
        ...,
        description="Start of reporting period (ISO date string, e.g. '2024-01-01')",
        examples=["2024-01-01"],
    )
    end_date: str = Field(
        ...,
        description="End of reporting period (ISO date string, e.g. '2024-03-31')",
        examples=["2024-03-31"],
    )


@router.post("/{client_id}/run", status_code=202)
async def trigger_report_run(
    client_id: str = Path(..., description="Internal client UUID from the DB"),
    body: RunReportRequest = ...,
):
    """
    Trigger a full report run for a client.

    Returns 202 immediately with a run_id and status='running'.
    The report is processed in a background thread — no request hangs,
    no gateway timeouts, no confusing frontend errors.

    Poll GET /reports/status/{run_id} until status is 'completed' or 'failed'.
    """
    try:
        result = await run_report(
            client_id=client_id,
            start_date=body.start_date,
            end_date=body.end_date,
        )
        return result

    except ValueError as exc:
        # Client not found, no metrics, bad config, etc.
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to start report run: {exc}") from exc


@router.get("/status/{run_id}")
async def get_report_run_status(
    run_id: str = Path(..., description="report_run UUID returned by POST /run"),
):
    """
    Poll the status of a specific report run.

    While processing:    status = 'running',   results = []
    On success:          status = 'completed', results = [...]
    On failure:          status = 'failed',    error_message = '...'
    """
    try:
        result = await get_run_status(run_id=run_id)
        return result

    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch run status: {exc}") from exc


@router.get("/{client_id}/latest")
async def get_latest_report_run(
    client_id: str = Path(..., description="Internal client UUID from the DB"),
):
    """
    Get the most recent completed report run for a client.

    Returns the full report_run row and its metrics (report_run_results).
    """
    try:
        result = await get_latest_run(client_id=client_id)
        return result

    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch latest report: {exc}") from exc

@router.post("/analyze")
async def analyze_report(
    payload: dict
):
    run = payload.get("run", {})
    insights = await analyze_client_report(run=run)
    return {"insights": insights}
