# SYMPAKIN V4.0 HANDOFF REPORT (CUSTOM LOCAL MEDICAL NLP PHASE)

- **Baseline Engine Ready:** V3.1 backend & reasoning engine are verified across all technical gates (`44/44` passing tests, `91.12%` coverage, `0` outbound dependencies).
- **Mandatory Integration Contract:** Implement V4.0 extraction strictly against [NLP_INTEGRATION_CONTRACT.md](NLP_INTEGRATION_CONTRACT.md).
- **Priority V4.0 Technical Tasks:**
  1. Replace coarse `COMMON_DDXPLUS_ALIASES` pain mapping (`chest pain -> E_53`) with body-localized extraction emitting both `E_53=PRESENT` and exact `E_55@V_*` codes.
  2. Train offline local NER/normalization + negation/uncertainty classifier over permitted `clinical_dialogues/` and `adaptive_questioning_research/` (`33,509` patient-facing questions) while preserving strict split isolation (`unverified_quarantine` excluded).
  3. Route low-confidence extractions (`< 0.70`) through confirmation turns (`requires_user_clarification=true`) without injecting synthetic `ABSENT` defaults.
  4. Optional Performance Follow-up: Pre-warm or index `disease_research_eligibility.parquet` / `risk_factors.parquet` / `triage_evidence.parquet` in DuckDB on startup to cut cold `/differential` latency (`555.678 ms` -> `< 15 ms`).
  5. Schedule external clinician review of `EMERGENCY_RED_FLAG_RULES` prior to any human-subject evaluation.
