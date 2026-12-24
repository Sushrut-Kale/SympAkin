# V3.1 BACKEND ADAPTER & END-TO-END PARITY REPORT

Module: [backend_adapter.py](../../nlp/integration/backend_adapter.py)

- `BackendNLPAdapter` separates `preview_extraction()` from transactional `apply_answer_turn()`, validating schema, confidence thresholds (`>= 0.70`), ambiguity status, and DDXPlus `possible_values` before calling `AssessmentService.submit_answer(...)`.
- **Manual-vs-NLP Parity Verified (`test_safety_bridge_and_backend_manual_vs_nlp_parity`):** Running `"No"` followed by `"Actually, I do have a fever"` via NLP matches manual `(E_91=ABSENT -> E_91=PRESENT, is_correction=True)` identically (`exact top-1 match ICD10CM:J069`, probability diff `< 1e-6`).
