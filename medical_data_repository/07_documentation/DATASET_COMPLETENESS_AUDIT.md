# Dataset Completeness Audit

- **Total source mentions discovered:** 203
- **Total unique canonical sources:** 147
- **Public/open sources:** 118
- **Credentialed/restricted/gated sources:** 29
- **Status breakdown:** `{"DOWNLOADED_AND_VERIFIED": 96, "DUPLICATE_ALIAS": 1, "NOT_A_DOWNLOADABLE_DATASET": 2, "SOURCE_UNAVAILABLE": 6, "CREDENTIALING_REQUIRED": 21, "METADATA_ONLY": 3, "AUTHENTICATION_REQUIRED": 5, "MANUAL_ACTION_REQUIRED": 8, "LICENSE_ACCEPTANCE_REQUIRED": 5}`

## Resolution of 96 vs 97 Dataset Discrepancy
verify_sources.py initially marked 97 sources VERIFIED_READY, including symcat_synthetic (SympCheck/NeuralSymptomChecker). Physical inspection caught that SympCheck/NeuralSymptomChecker contains Kedro pipeline code only (.gitkeep in data/01_raw) with zero raw data files, so finalize_registry_statuses.py reclassified it to NOT_A_DOWNLOADABLE_DATASET, leaving 96 DOWNLOADED_AND_VERIFIED sources (including 3 Google Drive supplemental sets: meddialog_en, meddialog_cn, meddg).

## Missing Supplied Documents
- `Pasted text(1).txt`, `Pasted text (2).txt`, and `Pasted text (3).txt` were not attached or present on disk.