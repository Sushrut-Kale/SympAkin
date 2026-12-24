# PRIVACY, PII REDACTION & LICENSE ISOLATION AUDIT

- **PII Scans & Quarantine Executed Locally:**
  - Masked cues across `conversations.parquet` / `dialogue_turns.parquet`: `PERSON_NAME_CUE = 8,920`, `URL = 9`.
  - High-risk direct identifier hits quarantined strictly to `nlp/data/quarantine/pii_quarantined_dialogues.parquet`: **`197` conversations** (`MRN` triggers removed from exports). Automated regex masking does NOT guarantee legal HIPAA Safe Harbor de-identification.
- **License & Quarantine Enforcement:**
  - `unverified_quarantine` (`25` datasets, `1,067,450` dialogues) and `restricted` (`31` datasets) completely excluded from training/validation/evaluation exports.
  - Permitted exports maintain strict separate files for `unrestricted` vs `research_only` across `training/`, `calibration/`, `validation/`, and `evaluation/`.
