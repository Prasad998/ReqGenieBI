"""
st_faiss_store.py
------------------
Semantic embedding backend using Sentence-Transformers + FAISS -- this is
the middle tier in the retrieval backend hierarchy:

    1. ChromaDB + Azure OpenAI embeddings   (production, needs API access)
    2. Sentence-Transformers + FAISS        (THIS FILE -- local model,
                                              no external API calls once the
                                              model weights are downloaded,
                                              but the download itself needs
                                              network the first time)
    3. LocalTfidfStore (lexical fallback)   (zero dependencies, zero network,
                                              what actually ran in this sandbox)

WHY THIS TIER EXISTS: Azure OpenAI embeddings require an API call (cost +
network latency) per chunk/query. A locally-hosted Sentence-Transformers
model removes that per-call cost and external dependency entirely, at the
cost of running inference on local CPU/GPU. FAISS (rather than a naive
numpy matmul) is used because it scales to millions of vectors with
sub-linear search (IndexHNSWFlat) while still supporting exact search
(IndexFlatIP) for smaller corpora like this one, so the same code scales
from a 250-doc demo corpus to the full 5,000-doc target without a rewrite.

NOT EXECUTED in this sandbox: no network to download the
`sentence-transformers/all-MiniLM-L6-v2` model weights, and `faiss-cpu`
isn't installed (no network to install it either). Syntax-checked only.
Run `pip install -r requirements.txt` in your real environment -- the
first call to `SentenceTransformerFaissStore.build()` will download the
model (~80MB, one-time, then cached locally).
"""
import os
import json
import logging
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

logger = logging.getLogger("st_faiss_store")

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # 384-dim, fast, no API key needed


@dataclass
class RetrievedDoc:
    page_content: str
    metadata: Dict[str, Any]
    score: float = 0.0


class SentenceTransformerFaissStore:
    def __init__(self, model_name: str = DEFAULT_MODEL):
        self.model_name = model_name
        self._model = None
        self._index = None
        self.texts: List[str] = []
        self.metadatas: List[Dict[str, Any]] = []
        self.dim: Optional[int] = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def build(self, texts: List[str], metadatas: List[Dict[str, Any]], batch_size: int = 64):
        import numpy as np
        import faiss

        model = self._load_model()
        embeddings = model.encode(texts, batch_size=batch_size, show_progress_bar=False,
                                   convert_to_numpy=True, normalize_embeddings=True)
        self.dim = embeddings.shape[1]

        # IndexFlatIP on normalized vectors == cosine similarity via inner product.
        # Swap for IndexHNSWFlat(dim, 32) if/when the corpus grows past ~100k chunks
        # (sub-linear search at a small recall cost) -- exact search is preferred
        # while the corpus is this small, per the "don't over-engineer" principle.
        index = faiss.IndexFlatIP(self.dim)
        index.add(embeddings.astype(np.float32))

        self._index = index
        self.texts = list(texts)
        self.metadatas = list(metadatas)

    def similarity_search(self, query: str, k: int = 4) -> List[RetrievedDoc]:
        import numpy as np

        if self._index is None or not self.texts:
            return []
        model = self._load_model()
        qvec = model.encode([query], convert_to_numpy=True, normalize_embeddings=True).astype(np.float32)
        scores, idxs = self._index.search(qvec, k)
        out = []
        for score, idx in zip(scores[0], idxs[0]):
            if idx < 0 or idx >= len(self.texts):
                continue
            out.append(RetrievedDoc(page_content=self.texts[idx], metadata=self.metadatas[idx], score=float(score)))
        return out

    def save(self, dir_path: str):
        import faiss
        os.makedirs(dir_path, exist_ok=True)
        faiss.write_index(self._index, os.path.join(dir_path, "index.faiss"))
        with open(os.path.join(dir_path, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"model_name": self.model_name, "dim": self.dim,
                       "texts": self.texts, "metadatas": self.metadatas}, f)

    @classmethod
    def load(cls, dir_path: str) -> Optional["SentenceTransformerFaissStore"]:
        import faiss
        index_path = os.path.join(dir_path, "index.faiss")
        meta_path = os.path.join(dir_path, "meta.json")
        if not (os.path.exists(index_path) and os.path.exists(meta_path)):
            return None
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        store = cls(model_name=meta["model_name"])
        store._index = faiss.read_index(index_path)
        store.dim = meta["dim"]
        store.texts = meta["texts"]
        store.metadatas = meta["metadatas"]
        return store
