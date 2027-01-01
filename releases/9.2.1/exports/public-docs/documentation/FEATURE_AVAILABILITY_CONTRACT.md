# FEATURE AVAILABILITY CONTRACT (PHASE 2)

## At Assessment Initiation (`t = 0`)
- Permitted inputs: `['age', 'chief_complaint', 'initial_symptom_id', 'sex']` (patient demographics `age`, `sex`, and presenting chief complaint / `initial_symptom_id`).

## During Sequential Questioning (`t = 1..K`)
- Permitted incremental inputs: ONLY the patient's explicit response (`PRESENT`, `ABSENT`, `UNCERTAIN`, `UNKNOWN`, categorical code, severity number) to the single question actively selected by the engine at step `t-1`.
- Prohibited inputs (`assert_no_target_columns` raises `LeakageViolationError`): `['confirmed_diagnosis_flag', 'diagnosis_confirmation_method', 'diagnosis_id', 'diagnosis_status', 'differential_diagnoses', 'discharge_summary', 'ground_truth_ddx', 'icd10_id', 'original_score', 'pathology', 'post_diagnostic_notes', 'triage_label', 'unasked_evidences']` plus ALL unasked symptoms in the simulator/database.
