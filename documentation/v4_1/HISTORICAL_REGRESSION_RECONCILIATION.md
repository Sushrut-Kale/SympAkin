# Historical Regression Inventory Reconciliation
- `medical_data_repository/10_tests/test_repository.py`: 20
- `ml/tests/test_math_and_ml.py`: 7
- `backend/tests/test_backend_api_security.py`: 8
- `backend/tests/test_v3_1_hardening.py`: 9
- `nlp/tests/test_nlp_data_pipeline.py`: 7
- `nlp/tests/test_v4_0_b_engine.py`: 6
- Subtotal V3.1/V4.0-B core regression = **57**.
- Added `test_v4_0_c_models.py` (7), `test_v4_0_d_hybrid.py` (7), `test_v4_0_e_evaluation_and_safety.py` (7) -> **78** pre-remediation.
- Added `test_v4_0_e_r_remediation.py` (6) + `test_v4_1_conversation.py` (5) -> **89 total executed tests** (`{"total_collected": 89, "total_passed": 89, "total_failed": 0, "total_skipped": 0, "venv_suite": {"collected": 82, "passed": 82, "failed": 0, "skipped": 0, "duration_s": 176.76}, "venv_nlp_suite": {"collected": 7, "passed": 7, "failed": 0, "skipped": 0, "duration_s": 16.01}, "per_file": {"test_repository.py": 20, "test_math_and_ml.py": 7, "test_backend_api_security.py": 8, "test_v3_1_hardening.py": 9, "test_nlp_data_pipeline.py": 7, "test_v4_0_b_engine.py": 6, "test_v4_0_c_models.py": 7, "test_v4_0_d_hybrid.py": 7, "test_v4_0_e_evaluation_and_safety.py": 7, "test_v4_0_e_r_remediation.py": 6, "test_v4_1_conversation.py": 5}}`).
