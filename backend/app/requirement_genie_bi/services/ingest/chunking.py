"""
chunking.py
-----------
Configurable, WORD-count-approximated token chunker used specifically for
the chunk-size experiments (512 vs 256 vs 128) described in the project
spec. This is intentionally separate from ingest_doc.py's existing
RecursiveCharacterTextSplitter-based chunk_text() (char-based, fixed
2000/300) so the existing BRD-generation pipeline is left untouched.

A real tokenizer (tiktoken) is used when available; otherwise falls back
to whitespace-token counting, which is what actually ran in the sandbox
this project was built in (no network to fetch tokenizer files).
"""
from typing import List

try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")
except Exception:
    _ENC = None


def _token_count(text: str) -> int:
    if _ENC is not None:
        return len(_ENC.encode(text))
    return len(text.split())


def chunk_text_by_tokens(text: str, chunk_size: int = 256, overlap: int = 32) -> List[str]:
    """
    Split text into overlapping chunks of approximately `chunk_size` tokens.
    Falls back to whitespace-word counting if tiktoken isn't installed.
    """
    if not text or not text.strip():
        return []

    words = text.split()
    if _ENC is None:
        # word-count approximation
        chunks = []
        start = 0
        while start < len(words):
            end = start + chunk_size
            chunks.append(" ".join(words[start:end]))
            if end >= len(words):
                break
            start = max(end - overlap, start + 1)
        return chunks

    # tiktoken-accurate path
    tokens = _ENC.encode(text)
    chunks = []
    start = 0
    while start < len(tokens):
        end = start + chunk_size
        chunk_tokens = tokens[start:end]
        chunks.append(_ENC.decode(chunk_tokens))
        if end >= len(tokens):
            break
        start = max(end - overlap, start + 1)
    return chunks
