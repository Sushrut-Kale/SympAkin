# DATASET INTEGRITY AUDIT (V3.1)

- **Snapshot ID:** `V2_FROZEN_2026_12_24` (Schema `2.0.0`)
- **Initial V3.0 Gap Found (`DEFECT_003`):** V3.0 hashed `62` integrated files in `05_integrated/`, omitting `5` files actually read by training/builder/terminology (`ddxplus_patients.parquet`, `ddxplus_evidence.parquet`, `ontology_symptoms.parquet`, `release_conditions.json`, `release_evidences.json`).
- **Remediated V3.1 Snapshot Verification:**
  - Total hashed manifest files: **`67`**
  - Existing files verified: **`67` / `67`** (`missing = 0`)
  - Size & Parquet row-count mismatches: **`0`**
  - Full SHA256 re-verified matches: **`67` / `67`** (`mismatches = 0`)
- **Verified Local Row Counts:**
  - `research_ready_core/` (12 Parquet files): **`84,595,620`** rows (including `44,267,405` `record_provenance.parquet`, `26,016,578` `patient_evidence.parquet`, `11,872,802` `differential_diagnoses.parquet`, `1,125,314` `disease_symptom_relations.parquet`, `153,348` `disease_research_eligibility.parquet`).
  - `patient_facing_questions_all_research.parquet`: **`33,509`** rows.
  - `unverified_quarantine/`: `10` Parquet files strictly excluded from runtime defaults.
