# AMBIGUITY RESOLUTION & CLARIFICATION REPORT

- **Coverage:** Integrates `18,529` multi-concept terms from `ambiguous_terms.parquet` plus curated ambiguity clusters (`"pressure"`, `"dizzy"` vs `"vertigo"`, `"stomach pain"` abdominal localization, `"chest tightness"` vs `"chest pain"`, `"ms"` abbreviation).
- **Clarification Routing:** Whenever an alias is clinically ambiguous without explicit disambiguation context (e.g. `"dizzy"` without `"spinning"`, `"stomach pain"`, or `"chest feels tight, don't know if pain"`), `link_and_check_ambiguity()` sets `clarification_required=True` and generates structured user options (`AMBIGUOUS_CHEST_PAIN_VS_TIGHTNESS`, `ANATOMICAL_LOCALIZATION_NEEDED`, etc.) while blocking auto-commit in `evidence_validator.py`.
