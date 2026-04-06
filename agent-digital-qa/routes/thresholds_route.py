import asyncio
import logging
from datetime import datetime, timezone

from fastapi import APIRouter

from services.halo_service import delete_halo_ticket
from services.storage_service import load_halo_tickets, save_halo_tickets
from services.threshold_service import recalibrate_audits, run_thresholds

logger = logging.getLogger("thresholds")

router = APIRouter(prefix="/thresholds")

# ── Background analysis state ──────────────────────────────────────────────
_analysis_state = {
    "running": False,
    "last_result": None,
    "started_at": None,
    "progress": None,
}


def _update_progress(message: str):
    """Callback to update progress from threshold_service."""
    _analysis_state["progress"] = message


@router.post("/run")
async def run_threshold_analysis():
    """
    Scan all audits, apply coaching and upsell thresholds, and create
    HaloPSA Service Management tickets for any new findings.
    Runs in the background - returns immediately.
    Idempotent — already-alerted streaks and tickets are skipped.
    """
    if _analysis_state["running"]:
        return {
            "status": "already_running",
            "message": "Threshold analysis is already in progress",
            "started_at": _analysis_state["started_at"],
            "progress": _analysis_state["progress"],
        }

    _analysis_state["running"] = True
    _analysis_state["started_at"] = datetime.now(timezone.utc).isoformat()
    _analysis_state["last_result"] = None
    _analysis_state["progress"] = "Starting..."

    async def _run():
        try:
            result = await run_thresholds(progress_callback=_update_progress)
            _analysis_state["last_result"] = result
            _analysis_state["progress"] = "Completed"
        except Exception as exc:
            logger.error(f"Background threshold analysis failed: {exc}")
            _analysis_state["last_result"] = {
                "status": "error",
                "error": str(exc),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            _analysis_state["progress"] = f"Error: {exc}"
        finally:
            _analysis_state["running"] = False

    asyncio.create_task(_run())

    return {
        "status": "accepted",
        "message": "Threshold analysis started in background. Poll /thresholds/status for results.",
        "started_at": _analysis_state["started_at"],
    }


@router.get("/status")
def get_analysis_status():
    """Return the current threshold analysis run status."""
    return {
        "running": _analysis_state["running"],
        "started_at": _analysis_state["started_at"],
        "progress": _analysis_state["progress"],
        "last_result": _analysis_state["last_result"],
    }


@router.get("/alerts")
def get_alerts():
    """Return all HaloPSA alerts created by previous threshold runs."""
    alerts = load_halo_tickets()
    coaching = [a for a in alerts if a.get("type") == "coaching"]
    upsell = [a for a in alerts if a.get("type") == "upsell"]
    return {
        "total": len(alerts),
        "coaching_count": len(coaching),
        "upsell_count": len(upsell),
        "alerts": sorted(alerts, key=lambda x: x.get("created_at", ""), reverse=True),
    }


@router.post("/reset")
async def reset_alerts():
    """
    Delete every HaloPSA ticket created by threshold analysis, then clear
    the local halo_tickets.json so a fresh run can be performed.
    """
    alerts = load_halo_tickets()
    deleted = 0
    skipped = 0
    errors: list[dict] = []

    for alert in alerts:
        halo_id = alert.get("halo_ticket_id")
        if not halo_id:
            skipped += 1
            continue
        try:
            result = await delete_halo_ticket(int(halo_id))
            if result:
                deleted += 1
            else:
                skipped += 1  # 404 — already gone
        except Exception as exc:
            errors.append({"halo_ticket_id": halo_id, "error": str(exc)})

    save_halo_tickets([])

    return {
        "deleted_from_halopsa": deleted,
        "skipped": skipped,
        "failed": len(errors),
        "errors": errors[:5],
        "local_records_cleared": True,
        "total_processed": len(alerts),
    }


@router.post("/recalibrate")
def recalibrate_scores():
    """
    One-shot audit score recalibration:
    • P8 (KB Linkage) and P9 (Tagging) always score 0 across this dataset
      — marks them N/A so they don't drag down the denominator.
    • P2 score of 3 (category_1 set, category_2 empty) bumped to 5
      for slightly more lenient minimum credit.
    Recalculates percentage for every affected audit and saves.
    Safe to run multiple times (idempotent).
    """
    return recalibrate_audits()
