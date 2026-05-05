import logging
import os
import time
from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, HTTPException, Request

from services.ai_audit_service import audit_single_webhook_ticket
from services.halo_service import fetch_halo_ticket, fetch_halo_ticket_actions, fetch_halo_ticket_time_entries

logger = logging.getLogger("webhook")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)s]  %(message)s",
    datefmt="%H:%M:%S",
)

router = APIRouter(prefix="/webhook")

# ── Deduplication & Rate Limiting ──────────────────────────────────────────
# Track recently processed tickets to avoid duplicate processing
_recent_tickets: OrderedDict[str, float] = OrderedDict()
_recent_lock = Lock()
_MAX_RECENT = 500  # Keep track of last 500 tickets
_DEDUP_WINDOW_SECS = 300  # 5 minutes - ignore duplicate webhooks for this period

# In-progress tracking to avoid concurrent processing of the same ticket
_in_progress: set[str] = set()
_in_progress_lock = Lock()

# Kill switch - can be disabled via env var or API
_webhooks_enabled = os.getenv("WEBHOOKS_ENABLED", "true").lower() in ("true", "1", "yes")
_webhooks_lock = Lock()


def _is_duplicate(ticket_id: str) -> bool:
    """Check if this ticket was recently processed. Returns True if duplicate."""
    now = time.time()
    with _recent_lock:
        # Clean old entries
        cutoff = now - _DEDUP_WINDOW_SECS
        expired = [k for k, v in _recent_tickets.items() if v < cutoff]
        for k in expired:
            del _recent_tickets[k]

        # Check if already processed
        if ticket_id in _recent_tickets:
            return True

        return False


def _mark_processed(ticket_id: str) -> None:
    """Mark a ticket as recently processed."""
    with _recent_lock:
        _recent_tickets[ticket_id] = time.time()
        # Trim to max size
        while len(_recent_tickets) > _MAX_RECENT:
            _recent_tickets.popitem(last=False)


def _try_start_processing(ticket_id: str) -> bool:
    """Try to start processing a ticket. Returns False if already in progress."""
    with _in_progress_lock:
        if ticket_id in _in_progress:
            return False
        _in_progress.add(ticket_id)
        return True


def _finish_processing(ticket_id: str) -> None:
    """Mark a ticket as finished processing."""
    with _in_progress_lock:
        _in_progress.discard(ticket_id)


@router.get("/status")
def webhook_status():
    """Return webhook processing status and config."""
    with _recent_lock:
        recent_count = len(_recent_tickets)
    with _in_progress_lock:
        in_progress_count = len(_in_progress)
        in_progress_list = list(_in_progress)
    with _webhooks_lock:
        enabled = _webhooks_enabled

    return {
        "webhooks_enabled": enabled,
        "recently_processed": recent_count,
        "in_progress_count": in_progress_count,
        "in_progress_tickets": in_progress_list[:10],
        "dedup_window_seconds": _DEDUP_WINDOW_SECS,
    }


@router.post("/enable")
def enable_webhooks():
    """Enable webhook processing."""
    global _webhooks_enabled
    with _webhooks_lock:
        _webhooks_enabled = True
    logger.info("Webhooks ENABLED via API")
    return {"webhooks_enabled": True}


@router.post("/disable")
def disable_webhooks():
    """Disable webhook processing (kill switch)."""
    global _webhooks_enabled
    with _webhooks_lock:
        _webhooks_enabled = False
    logger.warning("Webhooks DISABLED via API")
    return {"webhooks_enabled": False}


@router.post("/ticket-closed")
async def ticket_closed_webhook(request: Request):
    """
    Receive a ticket-closed event from HaloPSA, fetch the full ticket and its
    actions (notes) from the HaloPSA API, run a GPT-4.1-mini QA audit, and persist
    the result.

    Includes deduplication to handle HaloPSA sending duplicate webhooks.
    """
    # Kill switch check
    with _webhooks_lock:
        enabled = _webhooks_enabled
    if not enabled:
        logger.warning("Webhook received but webhooks disabled, ignoring")
        return {"status": "disabled", "message": "Webhooks are currently disabled"}

    logger.info("Webhook received: ticket-closed event")

    try:
        payload = await request.json()
    except Exception:
        logger.error("Failed to parse JSON payload")
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    if not payload:
        logger.error("Empty payload received")
        raise HTTPException(status_code=400, detail="Empty payload received")

    # HaloPSA sends object_id as the ticket identifier in the webhook payload
    ticket_id = (
        payload.get("object_id")
        or payload.get("id")
        or payload.get("ticket_id")
        or payload.get("ticketid")
    )

    if not ticket_id:
        logger.error("No ticket ID found in webhook payload")
        raise HTTPException(status_code=400, detail="Webhook payload missing ticket ID (object_id)")

    ticket_id = str(ticket_id)

    # ── Deduplication check ────────────────────────────────────────────────
    if _is_duplicate(ticket_id):
        logger.info(f"Duplicate webhook for ticket {ticket_id} — skipping (already processed recently)")
        return {"status": "duplicate", "ticket_id": ticket_id, "message": "Already processed recently"}

    # ── Concurrent processing check ────────────────────────────────────────
    if not _try_start_processing(ticket_id):
        logger.info(f"Ticket {ticket_id} already being processed — skipping")
        return {"status": "in_progress", "ticket_id": ticket_id, "message": "Already being processed"}

    try:
        logger.info(f"Ticket ID extracted from webhook  →  {ticket_id}")

        # Fetch full ticket details from HaloPSA
        logger.info(f"Fetching ticket {ticket_id} from HaloPSA ...")
        ticket = await fetch_halo_ticket(ticket_id)

        ticket_title = (
            ticket.get("summary") or ticket.get("title") or ticket.get("subject") or "Untitled"
        )
        logger.info(f"Ticket fetched  →  ID: {ticket_id}  |  Title: {ticket_title[:80]}")

        # Fetch ticket actions (notes) from HaloPSA
        logger.info(f"Fetching actions for ticket {ticket_id} from HaloPSA ...")
        actions = await fetch_halo_ticket_actions(ticket_id)
        logger.info(f"Actions fetched  →  {len(actions)} action(s) found")

        # Fetch dedicated time entries (more reliable than timetaken on actions)
        time_entries = await fetch_halo_ticket_time_entries(ticket_id)
        if time_entries:
            logger.info(f"Time entries fetched  →  {len(time_entries)} entry/entries found")
            # Merge into actions list so _calculate_time_spent_minutes sees all time sources
            actions = actions + time_entries

        logger.info("Sending ticket and actions to GPT-4.1-mini for QA audit ...")

        try:
            audit_result = audit_single_webhook_ticket(ticket, actions)
        except Exception as exc:
            logger.error(f"Audit failed for ticket {ticket_id}: {exc}")
            raise HTTPException(status_code=500, detail=f"Audit failed: {str(exc)}")

        logger.info(
            f"Audit complete  →  Grade: {audit_result['grade']}  |  "
            f"Score: {audit_result['percentage']}%  |  "
            f"Audit ID: {audit_result['audit_id']}"
        )
        logger.info("Result saved to audits store")

        # Mark as processed AFTER successful completion
        _mark_processed(ticket_id)

        return {
            "status": "audited",
            "ticket_id": ticket_id,
            "audit_id": audit_result["audit_id"],
            "grade": audit_result["grade"],
            "percentage": audit_result["percentage"],
        }

    finally:
        _finish_processing(ticket_id)
