from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from .controller import get_agent_config, save_agent_config

router = APIRouter(prefix="/configs", tags=["Agent Configs"])

class ConfigRequest(BaseModel):
    config_key: str
    config_value: Dict[str, Any]

@router.get("/{config_key}")
def read_config(config_key: str, x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = get_agent_config("agent-client-analyzer", config_key)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    return result

@router.post("/")
def write_config(request: ConfigRequest, x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    result = save_agent_config("agent-client-analyzer", request.config_key, request.config_value)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    return result
