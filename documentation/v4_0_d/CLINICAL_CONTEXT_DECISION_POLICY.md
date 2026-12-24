# Clinical Context Decision Policy
- Primary: V4.0-B deterministic NegEx/Experiencer/Temporality clause rules (validation weak macro-F1 `0.9327`).
- Secondary: `clinical_context_assertion` DistilBERT (`0.7242`) executes in shadow mode solely to detect high-confidence (`>= 0.72`) disagreement on urgent/uncertain mentions and trigger `SAFETY_REVIEW_REQUIRED` / clarification.
