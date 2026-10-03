"""
build_dwh_kb.py
----------------
Ingests the synthetic DWH corpus (synthetic_enterprise_dataset/) into the
`knowledge_base/<domain>` store, following the SAME manifest-driven approach
described in the project spec: manifest -> load -> chunk -> embed/index.

Usage:
    python build_dwh_kb.py --chunk-size 128 --overlap 16 --backend postgres

Backend priority under --backend auto: postgres -> chroma -> local.
(st_faiss isn't wired into this ingestion script's --backend choices --
it's reachable via store_factory.build_st_faiss_store directly if needed,
but wasn't part of the original ingestion CLI and this change doesn't
expand scope beyond what was asked.)

Produces, depending on which backend was actually used:
  - postgres: a table in POSTGRES_DSN (see store_factory.build_postgres_store)
  - chroma: knowledge_base/<domain>/chroma_db/
  - local:  knowledge_base/<domain>/local_store/
plus a chunk manifest (chunks_manifest.json) recording which
document/chunk each vector corresponds to, for evaluation and debugging.
"""
import os
import sys
import csv
import json
import argparse
import logging

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))

from app.requirement_genie_bi.services.ingest.document_loader import load_text
from app.requirement_genie_bi.services.ingest.chunking import chunk_text_by_tokens
from app.requirement_genie_bi.services.embeddings.store_factory import (
    build_local_store, build_postgres_store, _try_chroma,
)

logger = logging.getLogger("build_dwh_kb")

# NOTE: config.settings is intentionally NOT imported at module level here.
# config.py requires a populated .env (Azure OpenAI credentials) and pulls in
# langchain_openai; this script needs to run standalone (e.g. in a sandbox
# with no network / no .env) for local-backend testing, so the default
# domain-dir below is computed directly instead of via settings.KNOWLEDGE_BASE_DIR.
_APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
_DEFAULT_KB_DIR = os.path.join(_APP_ROOT, "knowledge_base")


def ingest(manifest_csv: str, dataset_root: str, domain_dir: str, chunk_size: int, overlap: int, backend: str = "auto"):
    rows = list(csv.DictReader(open(manifest_csv, encoding="utf-8")))

    texts, metadatas = [], []
    n_docs, n_chunks = 0, 0

    for row in rows:
        file_path = os.path.join(dataset_root, row["file_path"])
        if not os.path.exists(file_path):
            continue
        try:
            text = load_text(file_path, caption=row.get("title", ""))
        except ValueError:
            continue

        chunks = chunk_text_by_tokens(text, chunk_size=chunk_size, overlap=overlap)
        n_docs += 1
        for idx, chunk in enumerate(chunks):
            texts.append(chunk)
            metadatas.append({
                "document_id": row["document_id"],
                "document_type": row["document_type"],
                "domain": row["domain"],
                "project": row["project"],
                "chunk_index": idx,
                "chunk_size_config": chunk_size,
                "source": row["file_path"],
            })
            n_chunks += 1

    os.makedirs(domain_dir, exist_ok=True)
    collection_name = os.path.basename(domain_dir.rstrip("/"))

    used_backend = None

    # --- Tier 1: Postgres / pgvector (new top preference) ---
    if backend in ("postgres", "auto"):
        try:
            build_postgres_store(collection_name, texts, metadatas)
            used_backend = "postgres"
        except Exception as e:
            logger.info(f"Postgres ingestion unavailable ({e}); trying Chroma.")
            if backend == "postgres":
                raise RuntimeError(f"Postgres backend requested but unavailable: {e}")

    # --- Tier 2: Chroma (previous default, kept as fallback) ---
    if used_backend is None and backend in ("chroma", "auto"):
        chroma_store = _try_chroma(os.path.join(domain_dir, "chroma_db"), collection_name, require_nonempty=False)
        if chroma_store is not None:
            for i in range(0, len(texts), 100):
                chroma_store.add_texts(texts=texts[i:i + 100], metadatas=metadatas[i:i + 100])
            used_backend = "chroma"
        elif backend == "chroma":
            raise RuntimeError("Chroma backend requested but unavailable in this environment.")

    # --- Tier 3: local dependency-free fallback ---
    if used_backend is None:
        if backend not in ("auto",):
            raise RuntimeError(f"{backend} backend requested but unavailable in this environment.")
        build_local_store(domain_dir, texts, metadatas)
        used_backend = "local_tfidf"

    with open(os.path.join(domain_dir, "chunks_manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"n_documents": n_docs, "n_chunks": n_chunks, "chunk_size": chunk_size,
                   "overlap": overlap, "backend": used_backend}, f, indent=2)

    with open(os.path.join(domain_dir, "ingest_state.json"), "w", encoding="utf-8") as f:
        json.dump({"status": "complete", "backend": used_backend, "n_chunks": n_chunks}, f, indent=2)

    return {"n_docs": n_docs, "n_chunks": n_chunks, "backend": used_backend}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunk-size", type=int, default=128)
    parser.add_argument("--overlap", type=int, default=16)
    parser.add_argument("--backend", choices=["auto", "postgres", "chroma", "local"], default="auto")
    parser.add_argument("--dataset-root", default=os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "synthetic_enterprise_dataset"))
    parser.add_argument("--domain-dir", default=None)
    args = parser.parse_args()

    manifest_csv = os.path.join(args.dataset_root, "metadata", "manifest.csv")
    domain_dir = args.domain_dir or os.path.join(_DEFAULT_KB_DIR, "Pharma")

    result = ingest(manifest_csv, args.dataset_root, domain_dir, args.chunk_size, args.overlap, args.backend)
    print(json.dumps(result, indent=2))
