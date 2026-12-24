# HUMAN CLINICIAN & ANNOTATOR REVIEW PLAN

Exported Queue: [nlp/data/annotations/human_review_queue_v4_0_b.jsonl](../../nlp/data/annotations/human_review_queue_v4_0_b.jsonl) (`750` de-identified/redacted English patient turns; raw `patient_id` & `dialogue_id` stripped).

- **Stratified Sampling Counts:** `{"COMMON_SYMPTOM": 150, "UNCERTAINTY": 34, "AMBIGUOUS": 150, "HISTORICAL": 54, "ATTRIBUTES_MEASUREMENTS": 150, "FAMILY_HISTORY": 51, "NEGATION": 149, "SAFETY_CRITICAL": 9, "ALLERGY": 3}`
- **Workflow:** Dual-annotator span/assertion/attribute adjudication with clinician tie-break required on `SAFETY_CRITICAL`, `ALLERGY`, `AMBIGUOUS`, and `UNCERTAINTY` items BEFORE treating any dialogue corpus as independent gold evaluation truth.
