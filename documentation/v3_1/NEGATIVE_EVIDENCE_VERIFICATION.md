# NEGATIVE EVIDENCE & 6-VALUE SEMANTICS VERIFICATION

- **Six-Value Semantic Separation:** `binary_evidence_log_likelihood` and `categorical_evidence_log_likelihood` strictly apply:
  - `PRESENT`: `+log P(e | D)`
  - `ABSENT`: `+log(1 - P(e | D))` (explicitly reported negative evidence)
  - `UNKNOWN`, `UNCERTAIN`, `NOT_ASKED`, `NOT_APPLICABLE`: exact **`0.0`** log-likelihood delta across all classes (`test_six_value_presence_semantics_never_conflate_unknown_with_absent`).
- **Evidence Correction Integrity:** `is_correction=True` recomputes `lp = _initial_log_posterior(...)` over the revised `observed_answers` dict cleanly with zero floating-point accumulation drift (`test_defect_002_idempotency_conflict_and_evidence_correction`).
- **Clinical Ablation Evidence:** Removing explicit negative evidence (`ABSENT` updates) in V3.0 validation dropped EIG `B=15` Top-1 from `97.8%` to `65.93%`, confirming negative observations drive differential pruning in DDXPlus.
