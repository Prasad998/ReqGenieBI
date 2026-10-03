# About the files in documents/

The full 5,000-document corpus was generated and used for every number in evaluation_results/ --
that part is real and complete (metadata/manifest.csv lists all 5,000 rows, metadata/facts.json has
14,300 fact records, the ingestion and evaluation runs in this project's history were against the
full corpus).

What's NOT shipped in full: the raw document files themselves. 5,000 real .docx/.xlsx/.png files
came to 140MB, too large to hand over as part of this delivery. Instead:

- documents/ contains a 459-document sample (roughly 9%), stratified across every document type
  and project.
- Every document cited as a source in evaluation/golden_120.json is guaranteed to be in the sample
  (159 of the 459) -- so every golden question can be manually checked against the actual cited
  document, not just taken on faith.
- metadata/manifest.csv still lists all 5,000 documents, sampled or not. If a file_path from the
  manifest isn't under documents/, it wasn't included in this sample.

To get the rest, or to regenerate everything from scratch:

```bash
cd dataset_generator
python3 generate_corpus.py           # ~110 seconds, deterministic (seed=42), writes all 5,000 files
python3 generate_golden_dataset.py   # rebuilds golden_120.json from the corpus
```

Both scripts are deterministic, so re-running them reproduces the exact same corpus and golden set
that the evaluation numbers in this project were measured against.

## Reproducing the evaluation numbers exactly

The `experiments/chunking_stores/` directory (the 3 chunk-size vector stores used to produce
`evaluation_results/chunking_and_reranking_report.md` and `full_rag_pipeline_report.md`) is NOT
included in this zip -- each store is 18-28MB and fully reproducible in under 40 seconds. After
regenerating the full corpus above, rebuild them with:

```bash
cd ../backend/app/requirement_genie_bi/services/ingest
for CS in 128 64 32; do
  python3 build_dwh_kb.py --chunk-size $CS --overlap $((CS/8)) --backend local \
    --dataset-root ../../../../../synthetic_enterprise_dataset \
    --domain-dir ../../../../../experiments/chunking_stores/Pharma_c${CS}
done
```

Then re-run the eval scripts as shown in the top-level README.

**Important:** re-running ingestion against the 459-document sample shipped in this zip (instead of
the full regenerated 5,000) will NOT reproduce the reported numbers -- those numbers were measured
against the full corpus. Regenerate the full corpus first.
