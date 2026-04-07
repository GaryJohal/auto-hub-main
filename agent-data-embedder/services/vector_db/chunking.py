# chunking.py
from __future__ import annotations
from typing import List, Tuple

def _try_get_tokenizer():
    """
    Tries to use tiktoken if installed; otherwise falls back to a rough splitter.
    For production, install tiktoken for accurate token counts.
    """
    try:
        import tiktoken  # type: ignore
        enc = tiktoken.get_encoding("cl100k_base")
        return ("tiktoken", enc)
    except Exception:
        return ("fallback", None)

_TOKENIZER_KIND, _ENC = _try_get_tokenizer()

def count_tokens(text: str) -> int:
    if _TOKENIZER_KIND == "tiktoken" and _ENC is not None:
        return len(_ENC.encode(text))
    # fallback: rough estimate ~4 chars/token
    return max(1, len(text) // 4)

def split_into_token_chunks(text: str, max_tokens: int = 600, overlap_tokens: int = 200) -> List[str]:
    """
    Splits text into chunks using tokens with overlap.
    Uses tiktoken if available, else a rough fallback.
    """
    text = (text or "").strip()
    if not text:
        return []

    if overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be < max_tokens")

    if _TOKENIZER_KIND == "tiktoken" and _ENC is not None:
        tokens = _ENC.encode(text)
        chunks: List[str] = []
        start = 0
        while start < len(tokens):
            end = min(start + max_tokens, len(tokens))
            chunk_tokens = tokens[start:end]
            chunks.append(_ENC.decode(chunk_tokens))
            if end == len(tokens):
                break
            start = end - overlap_tokens
        return [c.strip() for c in chunks if c.strip()]

    # Fallback splitter: approximate "tokens" by words.
    # Not perfect but keeps the pipeline working without extra deps.
    words = text.split()
    # approx tokens ≈ words * 1.3 (very rough); implement overlap using word counts
    # We'll map "max_tokens" to a max word count conservatively:
    max_words = max(50, int(max_tokens / 1.3))
    overlap_words = max(10, int(overlap_tokens / 1.3))

    chunks: List[str] = []
    start = 0
    while start < len(words):
        end = min(start + max_words, len(words))
        chunk = " ".join(words[start:end]).strip()
        if chunk:
            chunks.append(chunk)
        if end == len(words):
            break
        start = end - overlap_words
    return chunks
