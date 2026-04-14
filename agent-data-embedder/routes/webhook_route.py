from typing import Optional, List, Dict
from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import os
import json

# Files import
from services.openai.client import generateInsight
from services.halo.fetchTicketData import fetch_ticket_data
from services.halo.haloTicketIdExtractor import extract_ticket_id
from services.halo.updateHaloTicket import update_halo_ticket
# New imports
from services.vector_db.ticket_prepare import make_chunk_records_for_ticket
from services.vector_db.vector_store import get_pinecone_index, upsert_chunk_records

load_dotenv()

router = APIRouter(prefix="/agent-data-embedder-api", tags=["webhook"])
cwd = os.getcwd()

class Ticket(BaseModel):
    id: int
    summary: str
    details: str
    priority_id: Optional[int] = None
    client_name: Optional[str] = None
    team: Optional[str] = None
    category_2: Optional[str] = None
    dateoccurred: Optional[str] = None
    dateclosed: Optional[str] = None
    responseSla: Optional[str] = None
    resolutionSla: Optional[str] = None
    actions: Optional[List[str]] = None

async def _process_ticket_core(ticket_data: Dict):
    ticket_id = extract_ticket_id(ticket_data)

    ticket = await fetch_ticket_data(ticket_id)

    insight = await generateInsight(ticket)

    # print(json.dumps(insight, indent=2))

    await update_halo_ticket(ticket_id, insight)
    print("ticket_updated")

    return ticket, insight


async def process_ticket(ticket_data: Dict):
    ticket, insight = await _process_ticket_core(ticket_data)

    processed_ticket = {
        "status": "insights_generated",
        "ticket": ticket[0],
        "data": insight
    }

    chunk_records = make_chunk_records_for_ticket(
        processed_ticket,
        max_tokens=600,
        overlap_tokens=200
    )

    index = get_pinecone_index(index_name="tickets-rag")

    upsert_chunk_records(index, chunk_records)

    output_path = f"{cwd}/utils/output/output.json"
    with open(output_path, "w") as file:
        json.dump(processed_ticket, file, indent=2)


async def process_new_ticket(ticket_data: Dict):
    await _process_ticket_core(ticket_data)


@router.post("/webhook")
async def receiveTicketPayload(ticket_data: Dict, background_tasks: BackgroundTasks):

    background_tasks.add_task(process_ticket, ticket_data)

    return JSONResponse(
        status_code=200,
        content={
            "status": "processing_started"
        }
    )

@router.post("/webhook/new-ticket")
async def receiveNewTicketPayload(ticket_data: Dict, background_tasks: BackgroundTasks):

    background_tasks.add_task(process_new_ticket, ticket_data)

    return JSONResponse(
        status_code=200,
        content={
            "status": "processing_started"
        }
    )