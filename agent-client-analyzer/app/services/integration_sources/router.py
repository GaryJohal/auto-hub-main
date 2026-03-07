from fastapi import APIRouter
from .service import list_sources, get_source, list_tools_for_source

router = APIRouter(prefix="/integration-sources", tags=["Integration Sources"])

@router.get("/")
def get_all_sources():
    return list_sources()

@router.get("/{source_id}/")
def get_one_source(source_id: str):
    return get_source(source_id)

@router.get("/{source_id}/tools/")
def get_source_tools(source_id: str):
    return list_tools_for_source(source_id)
