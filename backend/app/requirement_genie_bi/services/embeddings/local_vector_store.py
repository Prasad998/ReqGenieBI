"""
local_vector_store.py
----------------------
A dependency-free, fully deterministic vector store used as a FALLBACK
retrieval backend when Azure OpenAI embeddings / ChromaDB are not
reachable (e.g. no network, no API key configured -- exactly the
constraints this project was built under).

Method: hashed TF-IDF.
  - Each token is hashed (SHA-1, NOT Python's randomized `hash()`, which
    would silently break retrieval if the index is built in one process
    and queried in another) into one of `dim` buckets.
  - IDF is computed per-bucket across the corpus at build time.
  - Each chunk vector = L2-normalized(term_count * idf) over buckets.
  - Query vector is built the same way; cosine similarity = dot product.

This is NOT a semantic embedding model -- it is a transparent, inspectable
lexical baseline that requires no model download and no API key, so the
ingestion -> retrieval -> evaluation pipeline can run and produce real
numbers with zero external dependencies. Swap in AzureOpenAIEmbeddings +
ChromaDB (already wired in `kb_enrichment.py`) for production semantic
retrieval quality.

Exposes `.similarity_search(query, k)` returning objects with
`.page_content` / `.metadata`, matching the LangChain/Chroma retriever
interface so it's a drop-in swap everywhere in the app.
"""
import os
import json
import math
import hashlib
import re
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def _bucket(token: str, dim: int) -> int:
    # deterministic across processes/machines, unlike builtin hash()
    h = hashlib.sha1(token.encode("utf-8")).hexdigest()
    return int(h, 16) % dim


@dataclass
class RetrievedDoc:
    page_content: str
    metadata: Dict[str, Any]
    score: float = 0.0


class LocalTfidfStore:
    def __init__(self, dim: int = 4096):
        self.dim = dim
        self.idf: List[float] = [0.0] * dim
        self.vectors: List[Dict[int, float]] = []   # sparse: bucket -> weight
        self.texts: List[str] = []
        self.metadatas: List[Dict[str, Any]] = []

    # -----------------------------------------------------------------
    # Build
    # -----------------------------------------------------------------
    def build(self, texts: List[str], metadatas: List[Dict[str, Any]]):
        assert len(texts) == len(metadatas)
        n = len(texts)
        df = [0] * self.dim
        tokenized = []
        for t in texts:
            toks = _tokenize(t)
            buckets = set(_bucket(tok, self.dim) for tok in toks)
            for b in buckets:
                df[b] += 1
            tokenized.append(toks)

        self.idf = [math.log((n + 1) / (df[b] + 1)) + 1.0 for b in range(self.dim)]

        self.vectors = []
        for toks in tokenized:
            counts: Dict[int, float] = {}
            for tok in toks:
                b = _bucket(tok, self.dim)
                counts[b] = counts.get(b, 0.0) + 1.0
            vec = {b: c * self.idf[b] for b, c in counts.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            vec = {b: v / norm for b, v in vec.items()}
            self.vectors.append(vec)

        self.texts = list(texts)
        self.metadatas = list(metadatas)

    def add(self, texts: List[str], metadatas: List[Dict[str, Any]]):
        """Incrementally add documents, rebuilding IDF over the full accumulated corpus."""
        all_texts = self.texts + texts
        all_meta = self.metadatas + metadatas
        self.build(all_texts, all_meta)

    # -----------------------------------------------------------------
    # Query
    # -----------------------------------------------------------------
    def _vectorize_query(self, query: str) -> Dict[int, float]:
        toks = _tokenize(query)
        counts: Dict[int, float] = {}
        for tok in toks:
            b = _bucket(tok, self.dim)
            counts[b] = counts.get(b, 0.0) + 1.0
        vec = {b: c * self.idf[b] for b, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {b: v / norm for b, v in vec.items()}

    def similarity_search(self, query: str, k: int = 4) -> List[RetrievedDoc]:
        qvec = self._vectorize_query(query)
        if not qvec or not self.vectors:
            return []
        scores = []
        for i, dvec in enumerate(self.vectors):
            # dot product over the smaller of the two sparse vectors
            if len(qvec) < len(dvec):
                s = sum(w * dvec.get(b, 0.0) for b, w in qvec.items())
            else:
                s = sum(w * qvec.get(b, 0.0) for b, w in dvec.items())
            scores.append((s, i))
        scores.sort(key=lambda x: x[0], reverse=True)
        out = []
        for s, i in scores[:k]:
            out.append(RetrievedDoc(page_content=self.texts[i], metadata=self.metadatas[i], score=float(s)))
        return out

    # -----------------------------------------------------------------
    # Persistence
    # -----------------------------------------------------------------
    def save(self, dir_path: str):
        os.makedirs(dir_path, exist_ok=True)
        with open(os.path.join(dir_path, "store.json"), "w", encoding="utf-8") as f:
            json.dump({
                "dim": self.dim,
                "idf": self.idf,
                "vectors": [{str(k): v for k, v in vec.items()} for vec in self.vectors],
                "texts": self.texts,
                "metadatas": self.metadatas,
            }, f)

    @classmethod
    def load(cls, dir_path: str) -> Optional["LocalTfidfStore"]:
        path = os.path.join(dir_path, "store.json")
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        store = cls(dim=data["dim"])
        store.idf = data["idf"]
        store.vectors = [{int(k): v for k, v in vec.items()} for vec in data["vectors"]]
        store.texts = data["texts"]
        store.metadatas = data["metadatas"]
        return store
