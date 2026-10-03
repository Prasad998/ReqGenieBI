# Chunking + Reranking Experiment Results

Backend: local hashed-TF-IDF (dependency-free fallback -- see docs/EVALUATION.md for the production-embedding re-run procedure). k=5. Golden set: 120 questions.

| Chunk Size | Reranker | Recall@K | Precision@K | MRR | NDCG@K | Avg Latency (ms) |
|-----------:|:--------:|---------:|-------------:|----:|-------:|------------------:|
| 32 | No | 0.0455 | 0.0091 | 0.0139 | 0.0216 | 51.64 |
| 32 | Yes | 0.1 | 0.02 | 0.0405 | 0.0552 | 52.344 |
| 64 | No | 0.0818 | 0.02 | 0.027 | 0.0386 | 29.278 |
| 64 | Yes | 0.0727 | 0.0218 | 0.0683 | 0.0598 | 29.72 |
| 128 | No | 0.1045 | 0.0273 | 0.0495 | 0.058 | 17.998 |
| 128 | Yes | 0.0636 | 0.02 | 0.0492 | 0.046 | 18.341 |

**Best on this run (by Recall@K then Precision@K): chunk_size=128, reranker=off (Recall@K=0.1045, Precision@K=0.0273, MRR=0.0495).**

These numbers were produced by an actual run of run_experiments.py against the local hashed-TF-IDF fallback store, not estimated. Re-run with a real Chroma+Azure OpenAI embedding backend (see docs/EVALUATION.md) to get production-quality numbers -- semantic embeddings should be expected to outperform this lexical baseline, particularly on the 'reasoning' and 'multi_document' question categories.