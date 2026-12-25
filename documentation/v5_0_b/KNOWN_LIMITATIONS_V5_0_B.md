# Known Limitations (V5.0-B)
1. Non-probabilistic relevance scores (`ASSOCIATION_RELEVANCE_SCORE`), not calibrated clinical disease probabilities.
2. Cohorts 1-4 consist predominantly of rare diseases lacking patient-level evaluation cohorts.
3. V5.0-A ingested DDXPlus KG relationships via 220 French `release_conditions.json` keys while `patient_evidence.parquet` uses `E_*` IDs; only 4 `CANONICAL_TO_DDXPLUS` HPO anchors (`E_66`, `E_88`, `E_91`, `E_201`) bridge to Cohort 0 without guessing unverified French-to-`E_*` pairs.
4. Human annotation (`0/750`, `GATE_51`), clinician safety review (`GATE_52`), and independent clinical association qualification (`GATE_53`) remain externally `BLOCKED`.
