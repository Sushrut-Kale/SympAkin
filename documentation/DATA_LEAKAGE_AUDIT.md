# DATA LEAKAGE AUDIT REPORT (PHASE 2)

Generated: `2026-12-24T13:20:07Z`

- **DDXPlus Official Splits Measured:** `train=1,025,602`, `validate=132,448`, `test=134,529`
- **Cross-Split `patient_id` Overlap:** **`0`** (strictly zero overlap across `train`/`validate`/`test`)
- **Permitted Calibration Reserve (`train` hash sub-split):** `{'train_fit': 923032, 'calibration': 102570}`
- **Quarantined Dataset Leakage Check:** `{'unrestricted': [], 'research_only': []}` (zero quarantined datasets present inside `unrestricted/` or `research_only/`)
- **DDXPlus Synthetic Feature-Vector Note:** Because DDXPlus samples patients stochastically from 49 pathology Bayesian symptom models with discrete demographics, identical `(age, sex, chief_complaint, diagnosis_id)` tuples naturally recur across synthetic draws (`val_sigs=42,154`, `test_sigs=42,370`); patient IDs are strictly disjoint (`0` overlap) and `train_fit`, `calibration`, `validate`, and locked `test` partitions remain unaltered from official splits.
