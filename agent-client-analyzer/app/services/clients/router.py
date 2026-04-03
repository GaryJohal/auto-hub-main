from fastapi import APIRouter, Header, HTTPException
from typing import Dict, Any, List, Optional
from pydantic import BaseModel
from .controller import sync_clients, import_clients, get_imported_clients, get_active_source

router = APIRouter(prefix="/clients", tags=["Clients Integration"])

class SyncClientsRequest(BaseModel):
    params: Optional[Dict[str, Any]] = None

def hasPermission(user,required_permission: List[str]):
    if not user:
        return False
    user_permissions = user.get("permissions", [])
    return any(perm in user_permissions for perm in required_permission)

@router.post("/sync")
def trigger_client_sync(request: Optional[SyncClientsRequest] = None, x_user_name: str = Header(None)):
    """
    Looks up the CLIENT_SOURCE for agent-client-analyzer, 
    dynamically loads the integration tools, and invokes the standard get_clients() with optional kwargs.
    """
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    params = request.params if request else None
    result = sync_clients(agent_name="agent-client-analyzer", params=params)
    
    if not result.get("success", True):
        raise HTTPException(status_code=400, detail=result.get("error", "Unknown error occurred during client sync"))
        
    return result

@router.get("/source")
def get_client_sync_source(x_user_name: str = Header(None)):
    """
    Returns the active CLIENT_SOURCE config (e.g. 'halo-psa') for agent-client-analyzer.
    """
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = get_active_source(agent_name="agent-client-analyzer")
    
    if not result.get("success", True):
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to fetch active client source"))
        
    return result

@router.get("")
def list_imported_clients(x_user_name: str = Header(None)):
    """
    Returns the list of locally cached/managed clients for agent-client-analyzer.
    """
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = get_imported_clients(agent_name="agent-client-analyzer")
    
    if not result.get("success", True):
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to fetch imported clients"))
        
    return result

class ImportClientsRequest(BaseModel):
    clients_data: List[Dict[str, Any]]
    sync_with_connectwise: bool = False

@router.post("/import")
def trigger_client_import(request: ImportClientsRequest, x_user_name: str = Header(None)):
    """
    Receives an explicit list of JSON client objects and UPSERTs them 
    against the agent's internal Postgres representation. 
    """
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = import_clients(agent_name="agent-client-analyzer", clients_data=request.clients_data, sync_with_connectwise=request.sync_with_connectwise)
    
    if not result.get("success", True):
        raise HTTPException(status_code=400, detail=result)
        
    return result

@router.delete("/{client_id}")
def trigger_client_delete(client_id: str, x_user_name: str = Header(None)):
    """
    Deletes a specific managed client from this agent's database map.
    """
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    from .controller import delete_client
    result = delete_client(agent_name="agent-client-analyzer", client_id=client_id)
    
    if not result.get("success", False):
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to delete client"))
        
    return result
