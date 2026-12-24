# LEXICAL ENTITY LINKING & HARD-NEGATIVE AUDIT REPORT

Module: [linker.py](../../nlp/entity_linking/linker.py)

- **Scoring Function:** Weighted combination (`0.60 * RapidFuzz_token_sort + 0.40 * BM25_token_overlap`, floored cleanly at `1.0` for exact matches) + deterministic priority ordering (`curated_core` -> `unrestricted` -> `research_only`). All lexical scores carry `"score_type": "HEURISTIC_LEXICAL_SCORE_NOT_PROBABILITY"`.
- **Concept-Disjoint Validation Benchmark (`400 pos / 182 hard_neg / 200 neg` from V4.0-A validation split):**
  - `BM25 Only (thr=0.50)`: `P = 0.5172`, `R = 0.0375`, `F1 = 0.0699`, `hard_neg_FP = 0.0769`, `unrelated_FP = 0.0`.
  - `RapidFuzz Only (thr=0.65)`: `P = 0.4264`, `R = 0.2825`, `F1 = 0.3398`, `hard_neg_FP = 0.8352`.
  - `Combined Lexical Ranker (thr=0.55)`: `P = 0.4245`, `R = 0.1475`, `F1 = 0.2189`, `hard_neg_FP = 0.4396`, `unrelated_FP = 0.0`.
- **Key Scientific Finding:** Pure lexical similarity suffers high hard-negative false positives (`43.96%–83.52%`) on minimal pairs (`left chest` vs `right chest`, `dizziness` vs `vertigo`), motivating both our explicit `HARD_NEGATIVE_CLUSTERS` clarification guards in V4.0-B and semantic bi-encoders in V4.0-C.
