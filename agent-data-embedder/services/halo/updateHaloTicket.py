from dotenv import load_dotenv
import httpx, os

# Files import
from services.halo.fetchTicketData import fetch_halo_token

load_dotenv()

halo_resource_url = os.getenv("HALO_RESOURCE_URL")

async def update_halo_ticket(ticket_id, insights):
    token = await fetch_halo_token()
    url = halo_resource_url
    payload = [
        {
            "id":f"""{ticket_id}""",
            "apply_rules":True,
            "customfields":[
                {"id":"369","value":f"""{insights["issue"]}"""},
                {"id":"370","value":f"""{insights["sub_issue"]}"""},
                {"id":"371","value":f"""{insights["sub_client"]}"""},
                {"id":"372","value":f"""{insights["device_name"]}"""},
                {"id":"373","value":f"""{insights["client_ticket_id"]}"""}
            ],
            "utcoffset":300,
            "_refreshresponse":True
        }
    ]
    headers = {
        "Authorization": f"""Bearer {token}""",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        await client.post(f"""{url}/Tickets""", json=payload, headers=headers)