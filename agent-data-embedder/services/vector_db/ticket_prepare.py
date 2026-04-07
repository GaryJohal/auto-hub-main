# ticket_prepare.py
from __future__ import annotations
from typing import Any, Dict, List, Tuple
import json

from services.vector_db.chunking import split_into_token_chunks

def parse_actions(actions_json_str: str) -> List[Dict[str, Any]]:
    if not actions_json_str:
        return []
    try:
        return json.loads(actions_json_str)
    except Exception:
        return []

def build_action_text(actions: List[Dict[str, Any]]) -> str:
    """
    Turn action notes into a clean procedural narrative.
    You can customize formatting.
    """
    lines: List[str] = []
    for a in actions:
        who = (a.get("who") or "").strip()
        when = (a.get("whe_") or "").strip()
        note = (a.get("note") or "").strip()
        if not note:
            continue
        header = " - ".join([p for p in [who, when] if p])
        if header:
            lines.append(f"{header}\n{note}")
        else:
            lines.append(note)
    return "\n\n".join(lines).strip()

def build_description_text(description: str) -> str:
    # Optionally: remove boilerplate, signatures, etc.
    return (description or "").strip()

def build_insight_text(insights: str, resolution: str | None = None) -> str:
    insights = (insights or "").strip()
    resolution = (resolution or "").strip() if resolution else ""
    if resolution:
        return f"{insights}\n\nResolution: {resolution}".strip()
    return insights

def build_common_metadata(obj: Dict[str, Any]) -> Dict[str, Any]:
    """
    Creates metadata you want duplicated across *all* chunks.
    """
    ticket = obj.get("ticket") or {}
    data = obj.get("data", {}) or {}

    md = {
        "ticket_id": data.get("ticket_id") or ticket.get("id"),
        "client_ticket_id": data.get("client_ticket_id"),
        "device_name": data.get("device_name"),
        "client_name": data.get("client_name") or ticket.get("client"),
        "sub_client": data.get("sub_client"),
        "issue": data.get("issue"),
        "sub_issue": data.get("sub_issue"),
        "priority": ticket.get("priority"),
        "category": ticket.get("category"),
        "team": ticket.get("team"),
        "date_created": (ticket.get("date_created") or "")[:10],
        "date_closed": (ticket.get("date_closed") or "")[:10],
        "confidence": data.get("confidence"),
        "summary": ticket.get("summary"),
        # Add anything else that should be filterable.
    }
    # Drop None values
    return {k: v for k, v in md.items() if v is not None and v != ""}

def make_chunk_records_for_ticket(
    ticket_obj: Dict[str, Any],
    max_tokens: int = 600,
    overlap_tokens: int = 200,
) -> List[Dict[str, Any]]:
    """
    Returns a list of chunk records:
    [
      { "id": "...", "text": "...", "metadata": {...} },
      ...
    ]
    """
    ticket = ticket_obj.get("ticket") or {}
    data = ticket_obj.get("data", {}) or {}

    ticket_id = data.get("ticket_id") or ticket.get("id")
    if not ticket_id:
        raise ValueError("Missing ticket_id")

    common_md = build_common_metadata(ticket_obj)

    # 1) Build the 3 text streams
    insight_text = build_insight_text(data.get("insights", ""), data.get("resolution"))
    actions = parse_actions(ticket.get("ActionsJson", ""))
    action_text = build_action_text(actions)
    description_text = build_description_text(ticket.get("description", ""))

    # 2) Chunk each stream separately (token-based)
    typed_texts = {
        "insight": insight_text,
        "action": action_text,
        "description": description_text,
    }

    chunk_records: List[Dict[str, Any]] = []

    for chunk_type, full_text in typed_texts.items():
        chunks = split_into_token_chunks(full_text, max_tokens=max_tokens, overlap_tokens=overlap_tokens)
        total = len(chunks)
        for idx, chunk in enumerate(chunks, start=1):
            vector_id = f"{ticket_id}_{chunk_type}_{idx}"
            md = dict(common_md)
            md.update({
                "chunk_type": chunk_type,
                "chunk_index": idx,
                "total_chunks": total,
            })
            chunk_records.append({
                "id": vector_id,
                "text": chunk,
                "metadata": md,
            })

    return chunk_records
