import asyncio

from fastapi import APIRouter, Body
from pydantic import BaseModel

from services.guide_generator import generate_guide
from services.halopsa.update_ticket import add_note_to_ticket
from services.vector_search import search_kb, search_sharepoint, search_tickets

router = APIRouter(prefix="/agent-ai-assisted-ts")


class TicketBody(BaseModel):
    client_name: str
    ticket_description: str
    ticket_id: int
    ticket_title: str


@router.post("/aats-webhook")
async def receive_ticket_payload(ticket_obj: TicketBody = Body(...)):
    # Rewst uses "title | description" as the combined query, no truncation
    query = f"{ticket_obj.ticket_title} | {ticket_obj.ticket_description}"
    client_tag = ticket_obj.client_name.lower()

    # Step 2: Fetch vectors from all three spaces in parallel
    # top_k and score_threshold match Rewst workflow values
    # SharePoint has no client_tag filter (matches Rewst)
    kb_results, ticket_results, sharepoint_results = await asyncio.gather(
        asyncio.to_thread(search_kb, query, client_tag, 50, 0.35),
        asyncio.to_thread(search_tickets, query, client_tag, 1000, 0.4),
        asyncio.to_thread(search_sharepoint, query, "global", 20, 0.35),
    )

    # Step 3: Generate troubleshooting guide
    guide = await asyncio.to_thread(
        generate_guide,
        ticket_obj.ticket_title,
        ticket_obj.ticket_description,
        ticket_obj.client_name,
        kb_results,
        ticket_results,
        sharepoint_results,
    )

    # Step 4: Add guide as a note on the ticket
    await add_note_to_ticket(ticket_obj.ticket_id, guide)

    return {"status": "processed", "ticket_id": ticket_obj.ticket_id}
