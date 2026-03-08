"""
router.py
=========
FastAPI router — drop into your existing app.

Mount in your main app:
    from app.routers.report_runner import router as report_runner_router
    app.include_router(report_runner_router)

Endpoint:
    POST /reports/{client_id}/run

Request body:
    {
        "start_date": "2024-01-01",
        "end_date":   "2024-03-31"
    }

Response: full run result dict from report_runner.run_report()
"""

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, Field
from .service import get_latest_run
from .report_runner import run_report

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


@router.post("/{client_id}/run")
async def trigger_report_run(
    client_id: str = Path(..., description="Internal client UUID from the DB"),
    body: RunReportRequest = ...,
):
    """
    Trigger a full report run for a client.

    - Loads all enabled metrics for the client.
    - Executes tool metrics (substituting $start_date, $enddate, $client_id in params).
    - Evaluates derived metrics after their dependencies are resolved.
    - Persists a report_run row and one report_run_results row per metric.
    - Returns the full structured result.
    """
    try:
        result = await run_report(
            client_id=client_id,
            start_date=body.start_date,
            end_date=body.end_date,
        )
        return result

    except ValueError as exc:
        # Client not found, circular dep, bad config, etc.
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Report run failed: {exc}") from exc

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
        # Client not found
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch latest report: {exc}") from exc
