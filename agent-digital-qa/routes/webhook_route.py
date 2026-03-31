import logging

from fastapi import APIRouter, HTTPException, Request

from services.ai_audit_service import audit_single_webhook_ticket
from services.halo_service import fetch_halo_ticket, fetch_halo_ticket_actions

logger = logging.getLogger("webhook")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)s]  %(message)s",
    datefmt="%H:%M:%S",
)

router = APIRouter(prefix="/webhook")


@router.post("/ticket-closed")
async def ticket_closed_webhook(request: Request):
    """
    Receive a ticket-closed event from HaloPSA, fetch the full ticket and its
    actions (notes) from the HaloPSA API, run a GPT-4o QA audit, and persist
    the result.
    """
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

    logger.info("Sending ticket and actions to GPT-4o for QA audit ...")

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

    return {
        "status": "audited",
        "ticket_id": ticket_id,
        "audit_id": audit_result["audit_id"],
        "grade": audit_result["grade"],
        "percentage": audit_result["percentage"],
    }
