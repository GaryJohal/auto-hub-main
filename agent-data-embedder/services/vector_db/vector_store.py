# vector_store.py
from __future__ import annotations
from typing import Any, Dict, List, Sequence, Tuple
import os
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# --- Embedding (replace with your provider) ---
def embed_texts(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    all_embeddings = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]

        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=batch
        )

        all_embeddings.extend([item.embedding for item in response.data])

    return all_embeddings

# --- Pinecone client (adjust to your installed pinecone version) ---
def get_pinecone_index(index_name: str):
    """
    Pinecone SDK changed across versions.
    If you're using pinecone>=3.x:
      from pinecone import Pinecone
      pc = Pinecone(api_key=...)
      index = pc.Index(index_name)
    """
    try:
        from pinecone import Pinecone  # type: ignore
    except Exception as e:
        raise RuntimeError("Pinecone SDK not installed. pip install pinecone") from e

    api_key = os.environ.get("PINECONE_API_KEY")
    if not api_key:
        raise RuntimeError("Set PINECONE_API_KEY env var")

    pc = Pinecone(api_key=api_key)
    return pc.Index(index_name)

def upsert_chunk_records(index, chunk_records: List[Dict[str, Any]], batch_size: int = 50) -> None:
    """
    chunk_records: [{id, text, metadata}, ...]
    """
    # 1) embed
    texts = [r["text"] for r in chunk_records]
    vectors = embed_texts(texts)

    if len(vectors) != len(chunk_records):
        raise RuntimeError("Embedding count mismatch")

    # 2) upsert in batches
    items = []
    for r, vec in zip(chunk_records, vectors):
        items.append({
            "id": r["id"],
            "values": vec,
            "metadata": {**r["metadata"], "text": r["text"]},
        })

    for i in range(0, len(items), batch_size):
        batch = items[i:i+batch_size]
        index.upsert(vectors=batch)


def embed_texts_small(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=batch
        )
        all_embeddings.extend([item.embedding for item in response.data])
    return all_embeddings


def embed_texts_large(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        response = client.embeddings.create(
            model="text-embedding-3-large",
            input=batch
        )
        all_embeddings.extend([item.embedding for item in response.data])
    return all_embeddings


def upsert_kb_chunk_records(index, chunk_records: List[Dict[str, Any]], batch_size: int = 50) -> None:
    texts = [r["text"] for r in chunk_records]
    vectors = embed_texts_large(texts)
    if len(vectors) != len(chunk_records):
        raise RuntimeError("Embedding count mismatch")
    items = []
    for r, vec in zip(chunk_records, vectors):
        items.append({
            "id": r["id"],
            "values": vec,
            "metadata": r["metadata"],
        })
    for i in range(0, len(items), batch_size):
        batch = items[i:i+batch_size]
        index.upsert(vectors=batch)


def get_kb_index():
    from config.config import settings
    return get_pinecone_index(settings.PINECONE_KB_INDEX)


def get_tickets_index():
    from config.config import settings
    return get_pinecone_index(settings.PINECONE_TICKETS_INDEX)
