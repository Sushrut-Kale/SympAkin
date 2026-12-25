# Known Limitations (V4.1)
1. Independent human-annotated patient-language evaluation remains externally `BLOCKED` (`0/750` human-reviewed).
2. Clinician review of `backend/app/safety/screener.py` emergency red-flag rules remains `REQUIRES_CLINICIAN_REVIEW`.
3. Bayesian reasoning supports 49 synthetic DDXPlus pathologies only; recognized out-of-scope symptoms stay recorded under `unsupported_observations`.
4. English only; no voice, UI, or multilingual support.
