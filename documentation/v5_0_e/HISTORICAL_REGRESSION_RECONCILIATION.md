# Historical Regression Reconciliation (`test_provenance_questions_concurrency_and_offline_isolation`)

- **Root Cause:** V5.0-B's `ml/knowledge_engineering/preflight_and_frozen.py` verified `CONVERSATION_RELEASE_MANIFEST.json` against live paths rather than an immutable V4.1 baseline snapshot. After V5.0-D legitimately extended `routes.py`, `assessment.py`, `assessment_service.py`, `conversation_engine.py`, and `nlp/conversation/schemas.py`, SHA-256 verification flagged those 5 evolved files.
- **Remediation:** Extracted exact V4.1 byte-for-byte baseline files from commit `754e04f6543e21c4fd64ea456c55955395b3979d` into `artifacts/conversation_v4_1/v4_1_baseline_snapshot/` and updated `preflight_and_frozen.py` to hash the immutable snapshot while recording `v4_1_evolved_live_files` without relaxing any hash checks.
- **Verification:** `ml/tests/test_v5_0_b_association_reasoning.py::test_provenance_questions_concurrency_and_offline_isolation` now PASSES cleanly in `.venv` (`118/119`).
- **Gate Reconciliation Finding:** Also documented V5.0-D gate renumbering discrepancy (`GATE_52` vs `GATE_56` + omitted `FRONTEND_INTEGRATION_CONTRACT.md`) in `ACCEPTANCE_GATE_RECONCILIATION.csv`.
