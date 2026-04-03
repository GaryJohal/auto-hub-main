from fastapi import APIRouter

from services.halo_service import delete_halo_ticket
from services.storage_service import load_halo_tickets, save_halo_tickets
from services.threshold_service import recalibrate_audits, run_thresholds

router = APIRouter(prefix="/thresholds")


@router.post("/run")
async def run_threshold_analysis():
    """
    Scan all audits, apply coaching and upsell thresholds, and create
    HaloPSA Service Management tickets for any new findings.
    Idempotent — already-alerted streaks and tickets are skipped.
    """
    return await run_thresholds()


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
