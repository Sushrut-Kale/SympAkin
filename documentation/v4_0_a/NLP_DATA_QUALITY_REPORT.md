# NLP DATA QUALITY SUMMARY REPORT

- **Schema & Span Alignment Verification:** `0` invalid records (`0` character offset mismatches across tested gold & weak NER files, `0` broken relation IDs after `ner_weak.jsonl` repair).
- **Zero-Contradiction Semantic Verification:** `0` overlap between `positive_pairs.parquet` and `hard_negative_pairs.parquet` (`36,316` positives vs `1,651` hard negatives).
- **Checksum Verification:** All **`117` frozen NLP files** (`366.11 MB`) hashed via SHA256 inside [NLP_DATASET_VERSION_MANIFEST.json](../../nlp/data/manifests/NLP_DATASET_VERSION_MANIFEST.json).
- **Resource Efficiency:** Total `nlp/` directory storage consumed: **`366.38 MB`** (`0` bulk 64.45 GiB duplication into `nlp/`).
