from fastapi import APIRouter, Query
from typing import Optional
from .schemas import IntegrationToolCreate, IntegrationToolUpdate
from .service import (
    list_tools, create_tool, get_tool,
    update_tool, delete_tool, sync_all_tools
)

router = APIRouter(prefix="/integration-tools", tags=["Integration Tools"])

@router.post("/sync", status_code=200)
def synchronize_tools():
    return sync_all_tools()

@router.get("/")
def get_tools(source_id: Optional[str] = Query(None)):
    return list_tools(source_id=source_id)

@router.post("/", status_code=201)
def post_tool(payload: IntegrationToolCreate):
    return create_tool(payload)

@router.get("/{tool_id}/")
def get_one_tool(tool_id: str):
    return get_tool(tool_id)

@router.patch("/{tool_id}/")
def patch_tool(tool_id: str, payload: IntegrationToolUpdate):
    return update_tool(tool_id, payload)

@router.delete("/{tool_id}/", status_code=204)
def remove_tool(tool_id: str):
    delete_tool(tool_id)
    return None
