# MEDICAL SAFETY & UNCERTAINTY REPORT (PHASE 8)

- **Decoupled Screening:** `SafetyScreener` runs independently of top-ranked pathology probabilities at `start` and every `answer`.
- **Rules Grounded in Guidelines:** Red-flag criteria trace explicitly to `Semigran-45` vignettes, `CDC NHAMCS` immediacy levels, and `DDXPlus Severity=1` indicators, tagged `REQUIRES_CLINICIAN_REVIEW`.
- **Fail-Closed Design:** Unavailable safety subsystem returns HTTP `503 SAFETY_SUBSYSTEM_UNAVAILABLE` rather than continuing assessment unscreened.
- **OOD & Contradiction Handling:** Low-confidence symptom mappings or contradictory assertions trigger `UNSUPPORTED_PRESENTATION` or `contradictory_evidence=True` caution flags.
