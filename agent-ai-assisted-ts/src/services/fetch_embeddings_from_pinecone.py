from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.vector_db.vector_store import (
    embed_texts_large,
    embed_texts_small,
    get_kb_index,
    get_tickets_index,
)

router = APIRouter(prefix="/agent-data-embedder-api/rag", tags=["RAG"])

# Lazy-initialised index handles
_kb_index = None
_tickets_index = None


def _get_kb_index():
    global _kb_index
    if _kb_index is None:
        _kb_index = get_kb_index()
    return _kb_index


def _get_tickets_index():
    global _tickets_index
    if _tickets_index is None:
        _tickets_index = get_tickets_index()
    return _tickets_index


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    client_tag: str = "global"
    source_types: List[str] = []
    score_threshold: float = 0.35


class ResultItem(BaseModel):
    id: str
    score: float
    text: str
    title: str
    source_type: str
    category: str
    article_id: str
    file_path: str
    chunk_index: int
    total_chunks: int
    updated_date: str
    url: str


class TicketResultItem(BaseModel):
    id: str
    score: float
    text: str
    ticket_id: Optional[Any]
    client_ticket_id: Optional[Any]
    client_name: Optional[str]
    sub_client: Optional[str]
    device_name: Optional[str]
    issue: Optional[str]
    sub_issue: Optional[str]
    chunk_type: Optional[str]
    chunk_index: int
    total_chunks: int
    priority: Optional[str]
    category: Optional[str]
    team: Optional[str]
    date_created: Optional[str]
    date_closed: Optional[str]
    confidence: Optional[float]
    summary: Optional[str]


class QueryResponse(BaseModel):
    query: str
    results: List[ResultItem]
    total_results: int


class TicketQueryResponse(BaseModel):
    query: str
    results: List[TicketResultItem]
    total_results: int


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _build_filter(
    client_tag: str,
    source_types: List[str],
    force_source_types: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """Build a Pinecone metadata filter dict, or None if no filters apply."""
    conditions: List[Dict[str, Any]] = []

    effective_source_types = force_source_types if force_source_types is not None else source_types

    if effective_source_types:
        conditions.append({"source_type": {"$in": effective_source_types}})

    if client_tag and client_tag != "global":
        conditions.append({"client_tag": {"$eq": client_tag}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def _run_query(
    index,
    vector: List[float],
    top_k: int,
    filter_dict: Optional[Dict[str, Any]],
) -> List[Any]:
    kwargs: Dict[str, Any] = {
        "vector": vector,
        "top_k": top_k,
        "include_metadata": True,
    }
    if filter_dict:
        kwargs["filter"] = filter_dict
    result = index.query(**kwargs)
    return result.get("matches", [])


def _matches_to_ticket_results(
    matches: List[Any],
    score_threshold: float,
) -> List[TicketResultItem]:
    items: List[TicketResultItem] = []
    for m in matches:
        if m["score"] < score_threshold:
            continue
        meta = m.get("metadata", {})
        items.append(
            TicketResultItem(
                id=m["id"],
                score=m["score"],
                text=meta.get("text", ""),
                ticket_id=meta.get("ticket_id"),
                client_ticket_id=meta.get("client_ticket_id"),
                client_name=meta.get("client_name"),
                sub_client=meta.get("sub_client"),
                device_name=meta.get("device_name"),
                issue=meta.get("issue"),
                sub_issue=meta.get("sub_issue"),
                chunk_type=meta.get("chunk_type"),
                chunk_index=int(meta.get("chunk_index", 0)),
                total_chunks=int(meta.get("total_chunks", 0)),
                priority=meta.get("priority"),
                category=meta.get("category"),
                team=meta.get("team"),
                date_created=meta.get("date_created"),
                date_closed=meta.get("date_closed"),
                confidence=meta.get("confidence"),
                summary=meta.get("summary"),
            )
        )
    return items


def _matches_to_results(
    matches: List[Any],
    score_threshold: float,
) -> List[ResultItem]:
    items: List[ResultItem] = []
    for m in matches:
        if m["score"] < score_threshold:
            continue
        meta = m.get("metadata", {})
        items.append(
            ResultItem(
                id=m["id"],
                score=m["score"],
                text=meta.get("text", ""),
                title=meta.get("title", ""),
                source_type=meta.get("source_type", ""),
                category=meta.get("category", ""),
                article_id=meta.get("article_id", ""),
                file_path=meta.get("file_path", ""),
                chunk_index=int(meta.get("chunk_index", 0)),
                total_chunks=int(meta.get("total_chunks", 0)),
                updated_date=meta.get("updated_date", ""),
                url=meta.get("url", ""),
            )
        )
    return items


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/query", response_model=QueryResponse)
async def query_kb(req: QueryRequest):
    try:
        vector = embed_texts_large([req.query])[0]
        filter_dict = _build_filter(req.client_tag, req.source_types)
        matches = _run_query(_get_kb_index(), vector, req.top_k, filter_dict)
        results = _matches_to_results(matches, req.score_threshold)
        return QueryResponse(query=req.query, results=results, total_results=len(results))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/query-tickets", response_model=TicketQueryResponse)
async def query_tickets(req: QueryRequest):
    try:
        vector = embed_texts_small([req.query])[0]
        filter_dict = _build_filter(req.client_tag, req.source_types)
        matches = _run_query(_get_tickets_index(), vector, req.top_k, filter_dict)
        results = _matches_to_ticket_results(matches, req.score_threshold)
        return TicketQueryResponse(query=req.query, results=results, total_results=len(results))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/query-sharepoint", response_model=QueryResponse)
async def query_sharepoint(req: QueryRequest):
    try:
        vector = embed_texts_large([req.query])[0]
        filter_dict = _build_filter(
            req.client_tag,
            req.source_types,
            force_source_types=["sharepoint_pdf", "sharepoint_docx"],
        )
        matches = _run_query(_get_kb_index(), vector, req.top_k, filter_dict)
        results = _matches_to_results(matches, req.score_threshold)
        return QueryResponse(query=req.query, results=results, total_results=len(results))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health():
    return {"status": "ok"}
