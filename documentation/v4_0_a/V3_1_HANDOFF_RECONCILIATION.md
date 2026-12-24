# SYMPAKIN V3.1 TO V4.0-A HANDOFF RECONCILIATION

Generated: `2026-12-24`  
Reference Snapshot: `V2_FROZEN_2026_12_24` (SHA256-verified across `67` files)

## 1. Reconciliation of `44,267,405` vs `84,595,620` Row Counts

Independent inspection of [FINAL_REPOSITORY_SUMMARY_V2.json](file:///S:/SympAkin/medical_data_repository/11_exports/FINAL_REPOSITORY_SUMMARY_V2.json) and [FINAL_SYSTEM_STATUS_V3_1.json](file:///S:/SympAkin/documentation/v3_1/FINAL_SYSTEM_STATUS_V3_1.json) reconciles the difference **to the exact single row**:

- **`44,267,405` records (`record_provenance.parquet`):** Total non-provenance canonical medical records across all permitted (`unrestricted` + `research_only`) tables (`40,174,867` rows inside 10 core clinical Parquet tables + `1,649,823` `patients` + `1,649,823` `encounters` + `15,047` `anatomy_uberon` + `735,479` `medical_entity_mappings` + `42,366` `clinical_dialogues.jsonl` = **`44,267,405`**). Adding `3,405,649` quarantined records equals the `47,673,054` repository-wide integrated total.
- **`84,595,620` rows (`research_ready_core_sum` in V3.1):** Sum of all **12** Parquet files inside `05_integrated/research_ready_core/`, which includes the **`44,267,405`** provenance audit rows and **`153,348`** derived `disease_research_eligibility.parquet` rows (`40,174,867 + 44,267,405 + 153,348 = 84,595,620`).
- **Conclusion:** There is NO phantom data inflation or missing data; `44,267,405` counts unique medical records across permitted tiers, whereas `84,595,620` sums physical Parquet rows stored in `research_ready_core/` (double-counting metadata provenance rows and adding the derived eligibility table).

## 2. Preservation of V3.1 Acceptance Gates, Frozen Files & Locked Test

- **All 15 V3.1 Acceptance Gates** ([V3_1_ACCEPTANCE_GATES.json](file:///S:/SympAkin/documentation/v3_1/V3_1_ACCEPTANCE_GATES.json)) retain their exact definitions and statuses (`13 PASS`, `1 PASS_WITH_DOCUMENTED_LIMITATION` on `GATE_13` cold `/differential` scan latency, and `1 PARTIAL_EXTERNAL_BLOCKER` on `GATE_09` clinician review).
- **Exact Vector Collision Findings Preserved:** `validate` (`5.86%`) and `test` (`6.25%`) exact vector overlaps reflect legitimate DDXPlus Bayes-net generative recurrence (`93.75%` unseen combinations in `test`; `0` patient ID overlaps). Neither `ddxplus_test` (`134,529`) nor `validate` (`132,448`) will be reopened, tuned on, or exposed to V4.0-A NLP training.
- **Frozen V2 Snapshot Preserved:** All `67` SHA256-verified dependencies in [DATASET_VERSION_MANIFEST.json](file:///S:/SympAkin/artifacts/snapshot_v2_frozen/DATASET_VERSION_MANIFEST.json) remain read-only and unmodified.
- **External Safety Review Blocker Preserved:** All 4 rules in `EMERGENCY_RED_FLAG_RULES` (`REQUIRES_CLINICIAN_REVIEW`) remain an unresolved external blocker prior to human-subject or clinical deployment.
