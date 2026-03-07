from fastapi import HTTPException
from .db import (
    fetch_all_tools, insert_tool, fetch_tool_by_id,
    update_tool_record, soft_delete_tool
)
from scripts.register_tools import register_integration_tools
import traceback
import sys
import io

def sync_all_tools():
    # Capture print outputs from the sync script for the response
    old_stdout = sys.stdout
    new_stdout = io.StringIO()
    sys.stdout = new_stdout
    
    try:
        register_integration_tools()
        output = new_stdout.getvalue()
        return {"success": True, "message": "Tools synchronization complete.", "logs": output}
    except Exception as e:
        output = new_stdout.getvalue()
        return {"success": False, "error": str(e), "logs": output, "traceback": traceback.format_exc()}
    finally:
        sys.stdout = old_stdout

def list_tools(source_id: str = None):
    return fetch_all_tools(source_id)

def get_tool(tool_id: str):
    tool = fetch_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return tool

def create_tool(payload):
    try:
        return insert_tool(payload)
    except Exception as e:
        if "uq_tool_per_integration" in str(e):
            raise HTTPException(status_code=400, detail="A tool with this function_name already exists for this integration.")
        raise HTTPException(status_code=500, detail=str(e))

def update_tool(tool_id: str, payload):
    get_tool(tool_id)
    return update_tool_record(tool_id, payload)

def delete_tool(tool_id: str):
    get_tool(tool_id)
    soft_delete_tool(tool_id)
    return {"success": True, "message": "Tool deactivated"}
