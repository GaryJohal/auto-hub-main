from typing import List

from services.fetch_embeddings_from_pinecone import (
    _build_filter,
    _get_kb_index,
    _get_tickets_index,
    _matches_to_results,
    _matches_to_ticket_results,
    _run_query,
    ResultItem,
    TicketResultItem,
)
from services.vector_db.vector_store import embed_texts_large, embed_texts_small


def search_kb(
    query: str,
    client_tag: str = "global",
    top_k: int = 5,
    score_threshold: float = 0.35,
) -> List[ResultItem]:
    vector = embed_texts_large([query])[0]
    filter_dict = _build_filter(client_tag, [])
    matches = _run_query(_get_kb_index(), vector, top_k, filter_dict)
    return _matches_to_results(matches, score_threshold)


def search_tickets(
    query: str,
    client_tag: str = "global",
    top_k: int = 5,
    score_threshold: float = 0.35,
) -> List[TicketResultItem]:
    vector = embed_texts_small([query])[0]
    filter_dict = _build_filter(client_tag, [])
    matches = _run_query(_get_tickets_index(), vector, top_k, filter_dict)
    return _matches_to_ticket_results(matches, score_threshold)


def search_sharepoint(
    query: str,
    client_tag: str = "global",
    top_k: int = 5,
    score_threshold: float = 0.35,
) -> List[ResultItem]:
    vector = embed_texts_large([query])[0]
    filter_dict = _build_filter(
        client_tag,
        [],
        force_source_types=["sharepoint_pdf", "sharepoint_docx"],
    )
    matches = _run_query(_get_kb_index(), vector, top_k, filter_dict)
    return _matches_to_results(matches, score_threshold)
