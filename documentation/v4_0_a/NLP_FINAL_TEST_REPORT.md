# NLP & REGRESSION AUTOMATED TEST REPORT (V4.0-A)

- **Pytest Run (`nlp/tests` + `ml/tests` + `backend/tests`):** **`31 passed, 0 failed, 0 skipped`** in `3.06 s`:
  - `7` new V4.0-A dataset pipeline tests ([test_nlp_data_pipeline.py](../../nlp/tests/test_nlp_data_pipeline.py)): source registry (147 entries), gold & weak NER schema/offset/BIO/BIOES integrity, zero cross-split group overlap, zero semantic contradictions + clinical hard-negatives (`dizziness` vs `vertigo`, `nausea` vs `vomiting`, `chest pain` vs `chest tightness`), contrastive/historical/family/hypothetical/attribute binding invariants, PII masking & EN/ZH separation, offline socket-blocked annotation + manifest SHA256 verification.
  - `24` preserved V3.1 ML & FastAPI backend tests (`0` regressions).
- **V2 Dataset Repository Suite:** `20 passed, 0 failed, 0 skipped` verified in V3.1; frozen V2 dataset (`67` manifest files) untouched.
