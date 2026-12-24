# NLP LEAKAGE PREVENTION REPORT

Split Manifests: [NLP_SPLIT_MANIFEST.json](../../nlp/data/manifests/NLP_SPLIT_MANIFEST.json), [NLP_SPLIT_ASSIGNMENTS.parquet](../../nlp/data/manifests/NLP_SPLIT_ASSIGNMENTS.parquet), [NLP_EVALUATION_ISOLATION.json](../../nlp/data/manifests/NLP_EVALUATION_ISOLATION.json)

- **Zero Cross-Split Group Overlap Verified Programmatically (`test_split_isolation_and_no_cross_split_group_overlap`):**
  - `ner_gold`: grouped strictly by `pmid`, honoring MedMentions & NCBI Disease official dev (`validation=978`) and test (`evaluation=979`) partitions (`0` overlap).
  - `semantic_matching`: concept-disjoint splits grouped strictly by `canonical_concept_id`.
  - `dialogue_understanding` / `ner_weak` / `clinical_context`: grouped strictly by `patient_group_id:dialogue_id` (`0` conversation or patient leakage across splits; `context_examples.jsonl` includes strictly prior turns only).
- **Protected V3.1 Boundaries:** `ddxplus_test` (`134,529`) and `ddxplus_validate` (`132,448`) excluded completely from all NLP pipelines.
