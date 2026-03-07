from fastapi import HTTPException
from .db import fetch_all_sources, fetch_source_by_id, fetch_tools_by_source_id

def list_sources():
    return fetch_all_sources()

def get_source(source_id: str):
    source = fetch_source_by_id(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Integration source not found")
    return source

def list_tools_for_source(source_id: str):
    # Validates existence explicitly
    get_source(source_id)
    return fetch_tools_by_source_id(source_id)
