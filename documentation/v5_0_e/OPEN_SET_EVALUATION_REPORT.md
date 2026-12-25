# Open-Set 8-Category & Untouched SCIN Challenge Evaluation

Evaluated all 8 out-of-scope / boundary stress categories (`A..H`) plus `n=30` untouched `SCIN` (`fresh_independent_eligible=True`) cases outside the 49 DDXPlus pathologies:

- **SCIN Outside-49 Abstention Recall (V3.1):** **`1.0`** (`30/30` cleanly abstained)
- **SCIN False Acceptance Rate (V3.1):** **`0.0`**
- **Association Execution on SCIN Records:** `0` (because SCIN research-only rows in `patient_case_summaries.parquet` currently contain null symptom lists)
- **Category Details:** `unsupported_symptoms`, `unusual_in_scope`, `nonmedical`, and `incompatible_setting` cleanly abstained (`all_skipped_or_abstained=True`); `contradictory` flagged `safety_status=CAUTION`.
