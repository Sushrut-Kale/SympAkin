# DATA LEAKAGE THREAT MODEL (PHASE 2)

## Threat Surface & Structural Controls

| Leakage Class | Specific Risk in SympAkin | Enforced Technical Control |
| --- | --- | --- |
| **Patient / Encounter Leakage** | Longitudinal encounters (`mimic_iv_ed_demo` 64 patients -> 222 stays) or split overlaps | Grouped patient splits + verified `0` cross-split patient_id overlap on DDXPlus (`LockedSplitGuard`) |
| **Split / Hyperparameter Leakage** | Repeated tuning or calibration fitting against `test` | `test_locked = True`; calibration reserved deterministically (`10%` of `train`); dev tuning strictly on `validate` |
| **Target & Code Leakage** | `diagnosis_id`, `differential_diagnoses`, `ICD10_code`, `triage_label` entering inputs | Explicit `FORBIDDEN_TARGET_COLUMNS` check (`assert_no_target_columns`) at feature construction |
| **Temporal Leakage** | Using downstream lab/ED discharge diagnoses at assessment `t=0` | `PERMITTED_T0_FEATURES = {age, sex, initial_symptom_id, chief_complaint}` |
| **Adaptive Questioning Leakage** | Question selector seeing unasked symptoms or hidden pathology | Air-gapped `PatientSimulatorView` (private `_hidden_evidences`, `_hidden_diagnosis`) vs immutable `DisclosedState` |
| **Cross-Dataset / Duplicate Leakage** | `sully_open_clinical` compiling `aci_bench`/`primock57`/`fareez_osce`, `postzeun` duplicating `fareez_osce`, Kaggle clones | `duplicate_registry.csv` isolation + quarantine exclusion by default |
| **Knowledge Graph / Calibration Leakage** | Fitting symptom probabilities on test patients | Priors & likelihoods estimated strictly from `train_fit`; calibration fit strictly on `calibration` sub-split |
