# Local Human Annotation & Adjudication Workflow

- Editable export created at `nlp/data/annotations/human_review_queue_v4_0_b.csv` containing `750` redacted patient-language review items marked `PENDING_HUMAN_REVIEW`.
- Adjudication import validator (`nlp/annotation/human_review_workflow.py::validate_imported_human_review`) enforces reviewer ID provenance, valid character offsets, valid clinical context enums, disagreement holdout tracking, and strict rejection of any overlap against evaluation group texts.
- Zero simulated or synthetic human annotations were fabricated.
