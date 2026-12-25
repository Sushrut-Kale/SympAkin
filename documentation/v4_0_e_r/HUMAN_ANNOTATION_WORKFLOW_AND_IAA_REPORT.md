# Offline Human Annotation Workflow & IAA Readiness
- Current human-reviewed count: `0/750` (`PENDING_HUMAN_REVIEW`, honestly preserved).
- Added `export_double_blind_review_package()` + `compute_inter_annotator_agreement()` (Cohen's kappa & span F1) in `nlp/annotation/human_review_workflow.py`; double-blind CSV sheets written to `artifacts/nlp_v4_0_e_r/annotation_protocol/double_blind/`.
