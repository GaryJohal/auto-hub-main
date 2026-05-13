import asyncio
import logging
import os
import time
from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import JSONResponse

from services.ai_audit_service import audit_single_webhook_ticket
from services.halo_service import fetch_halo_ticket, fetch_halo_ticket_actions, fetch_halo_ticket_time_entries
from services.ticket_qa_board_service import get_ticket_qa_global_config, is_board_auditable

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


async def _process_ticket(ticket_id: str) -> None:
    """Fetch ticket data from HaloPSA and run the QA audit in the background."""
    try:
        logger.info(f"[{ticket_id}] Fetching ticket from HaloPSA ...")
        ticket = await fetch_halo_ticket(ticket_id)
        ticket_title = ticket.get("summary") or ticket.get("title") or ticket.get("subject") or "Untitled"
        logger.info(f"[{ticket_id}] Ticket fetched  →  {ticket_title[:80]}")

        # Board whitelist check — strict mode: skip if board not enabled
        team = ticket.get("team") or ticket.get("team_name") or ""
        if not is_board_auditable(team):
            logger.info(f"[{ticket_id}] Board '{team}' not in Ticket QA whitelist — skipping audit")
            return

        logger.info(f"[{ticket_id}] Fetching actions ...")
        actions = await fetch_halo_ticket_actions(ticket_id)
        logger.info(f"[{ticket_id}] {len(actions)} action(s) found")

        time_entries = await fetch_halo_ticket_time_entries(ticket_id)
        if time_entries:
            logger.info(f"[{ticket_id}] {len(time_entries)} time entry/entries found")
            actions = actions + time_entries

        logger.info(f"[{ticket_id}] Sending to GPT-4.1-mini for QA audit ...")
        # audit_single_webhook_ticket is synchronous — run in thread pool so the
        # event loop stays free for other requests during the OpenAI call
        audit_result = await asyncio.to_thread(audit_single_webhook_ticket, ticket, actions)

        logger.info(
            f"[{ticket_id}] Audit complete  →  Grade: {audit_result['grade']}  |  "
            f"Score: {audit_result['percentage']}%  |  Audit ID: {audit_result['audit_id']}"
        )
        _mark_processed(ticket_id)

    except Exception as exc:
        logger.error(f"[{ticket_id}] Background audit failed: {exc}")
    finally:
        _finish_processing(ticket_id)


@router.post("/ticket-closed", status_code=202)
async def ticket_closed_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Receive a ticket-closed event from HaloPSA and immediately return 202.
    The full ticket fetch + QA audit runs in the background so HaloPSA is
    never left waiting and dashboard requests are never blocked.
    """
    with _webhooks_lock:
        enabled = _webhooks_enabled
    if not enabled:
        logger.warning("Webhook received but webhooks disabled, ignoring")
        return {"status": "disabled", "message": "Webhooks are currently disabled"}

    # Check global auto-audit toggle (DB config)
    global_cfg = get_ticket_qa_global_config()
    if not global_cfg.get("auto_audit_enabled", True):
        logger.info("Webhook received but auto-audit is disabled in Ticket QA settings, ignoring")
        return {"status": "disabled", "message": "Auto-audit is currently disabled"}

    logger.info("Webhook received: ticket-closed event")

    try:
        payload = await request.json()
    except Exception:
        logger.error("Failed to parse JSON payload")
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    if not payload:
        logger.error("Empty payload received")
        raise HTTPException(status_code=400, detail="Empty payload received")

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

    if _is_duplicate(ticket_id):
        logger.info(f"[{ticket_id}] Duplicate webhook — skipping")
        return JSONResponse(status_code=200, content={"status": "duplicate", "ticket_id": ticket_id, "message": "Already processed recently"})

    if not _try_start_processing(ticket_id):
        logger.info(f"[{ticket_id}] Already being processed — skipping")
        return JSONResponse(status_code=200, content={"status": "in_progress", "ticket_id": ticket_id, "message": "Already being processed"})

    background_tasks.add_task(_process_ticket, ticket_id)
    logger.info(f"[{ticket_id}] Queued for background processing")
    return JSONResponse(status_code=202, content={"status": "accepted", "ticket_id": ticket_id})
