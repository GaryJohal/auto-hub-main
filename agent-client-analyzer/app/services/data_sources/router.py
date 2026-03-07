from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from .controller import add_new_datasource, get_datasources, get_integration_definitions

router = APIRouter(prefix="/data-sources", tags=["Data Sources"])

class DataSourceRequest(BaseModel):
    integration_name: str
    auth_type: str
    metadata: Optional[Dict[str, Any]] = None
    secrets: Optional[Dict[str, Any]] = None

@router.post("")
def create_data_source(request: DataSourceRequest, x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    # In a real app we might check if this user has "edit_configs" permission
    
    result = add_new_datasource(
        agent_name="agent-client-analyzer",
        integration_name=request.integration_name,
        auth_type=request.auth_type,
        metadata=request.metadata,
        secrets=request.secrets
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    return result

@router.get("/definitions")
def list_integration_definitions(x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = get_integration_definitions()
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
        
    return result

@router.get("")
def list_data_sources(x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = get_datasources(agent_name="agent-client-analyzer")
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    return result
