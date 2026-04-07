from dotenv import load_dotenv
import os
import httpx
import json

load_dotenv()

cwd = os.getcwd()
halo_auth_url = os.getenv("HALO_AUTH_URL")
halo_resource_url = os.getenv("HALO_RESOURCE_URL")
client_id = os.getenv("HALO_CLIENT_ID")
client_secret = os.getenv("HALO_CLIENT_SECRET")

def buildSQL(ticket_id):
    return f"""
        SELECT f.faultid as [id], f.symptom as [summary], f.symptom2 as [description], f.seriousness as [priority], f.slastate as [resolution_sla], f.category3 as [category], a.aareadesc as [client], f.slaresponsestate as [response_sla], f.sectio_ as [team], f.dateoccured as [date_created], f.datecleared as [date_closed], ISNULL((SELECT ac.actionnumber, ac.actoutcome, ac.who, ac.whe_, ac.note, ac.timetaken FROM Actions ac WHERE ac.faultid=f.faultid AND ac.timetaken>0.1 FOR JSON PATH),'[]') AS ActionsJson FROM Faults f JOIN Area a ON a.aarea=f.areaint WHERE f.faultid={ticket_id}
    """
    

async def fetch_halo_token():
    url = halo_auth_url
    data = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "all"
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(url, data=data)
        return response.json()["access_token"]
    return


async def fetch_ticket_data(ticket_id):
    token = await fetch_halo_token()
    url = halo_resource_url
    sql = buildSQL(ticket_id)
    payload = [
        {
            "_loadreportonly": True,
            "sql": sql
        }
    ]
    headers = {
        "Authorization": f"""Bearer {token}""",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(f"""{url}/Report""", json=payload, headers=headers)
        with open(f"{cwd}/utils/output/ticket_output.json", "w") as file:
            json.dump(response.json()["report"]["rows"], file, indent=2)
    return response.json()["report"]["rows"]