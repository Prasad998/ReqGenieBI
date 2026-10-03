# Chunking + Reranking Experiment Results

Backend(s) actually used: chroma. k=5. Golden set: 120 questions.

| Chunk Size | Reranker | Recall@K | Precision@K | MRR | NDCG@K | Avg Latency (ms) |
|-----------:|:--------:|---------:|-------------:|----:|-------:|------------------:|
| 128 | No | 0.15 | 0.0345 | 0.0973 | 0.104 | 566.659 |
| 128 | Yes | 0.0909 | 0.0236 | 0.0703 | 0.0667 | 518.65 |

**Best on this run (by Recall@K then Precision@K): chunk_size=128, reranker=off, backend=chroma (Recall@K=0.15, Precision@K=0.0345, MRR=0.0973).**

These numbers were produced by an actual run of run_experiments.py, not estimated.