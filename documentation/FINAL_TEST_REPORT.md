# V3 FINAL AUTOMATED TEST & COVERAGE REPORT (PHASE 13)

Generated: `2026-12-24T13:38:06Z`  
Command: `pytest ml/tests backend/tests --cov=backend/app --cov=ml`  
Overall Line Coverage: **`88.95%`** (`1006` / `1131` statements)

## Module Coverage Breakdown

| Module | Statements | Covered | Coverage % |
| --- | --- | --- | --- |
| backend/app/__init__.py | 0 | 0 | 100.0% |
| backend/app/api/__init__.py | 0 | 0 | 100.0% |
| backend/app/api/v1/__init__.py | 0 | 0 | 100.0% |
| backend/app/api/v1/routes.py | 52 | 52 | 100.0% |
| backend/app/config/__init__.py | 0 | 0 | 100.0% |
| backend/app/config/settings.py | 31 | 31 | 100.0% |
| backend/app/core/__init__.py | 0 | 0 | 100.0% |
| backend/app/core/exceptions.py | 37 | 36 | 97.3% |
| backend/app/explainability/__init__.py | 0 | 0 | 100.0% |
| backend/app/explainability/explainer.py | 38 | 34 | 89.5% |
| backend/app/inference/__init__.py | 0 | 0 | 100.0% |
| backend/app/inference/math_engine.py | 102 | 85 | 83.3% |
| backend/app/knowledge_graph/__init__.py | 0 | 0 | 100.0% |
| backend/app/knowledge_graph/retriever.py | 40 | 37 | 92.5% |
| backend/app/main.py | 56 | 53 | 94.6% |
| backend/app/observability/__init__.py | 0 | 0 | 100.0% |
| backend/app/observability/logger.py | 12 | 12 | 100.0% |
| backend/app/questioning/__init__.py | 0 | 0 | 100.0% |
| backend/app/questioning/eig_policy.py | 72 | 62 | 86.1% |
| backend/app/safety/__init__.py | 0 | 0 | 100.0% |
| backend/app/safety/screener.py | 72 | 65 | 90.3% |
| backend/app/schemas/__init__.py | 0 | 0 | 100.0% |
| backend/app/schemas/assessment.py | 109 | 109 | 100.0% |
| backend/app/security/__init__.py | 0 | 0 | 100.0% |
| backend/app/security/auth_and_limits.py | 29 | 26 | 89.7% |
| backend/app/services/__init__.py | 0 | 0 | 100.0% |
| backend/app/services/assessment_service.py | 240 | 204 | 85.0% |
| backend/app/sessions/__init__.py | 0 | 0 | 100.0% |
| backend/app/sessions/repository.py | 145 | 130 | 89.7% |
| backend/app/terminology/__init__.py | 0 | 0 | 100.0% |
| backend/app/terminology/resolver.py | 47 | 37 | 78.7% |
| ml/model_registry/__init__.py | 0 | 0 | 100.0% |
| ml/model_registry/registry.py | 49 | 33 | 67.3% |

## Raw Pytest Output
```text
============================= test session starts =============================
platform win32 -- Python 3.13.13, pytest-9.2.0, pluggy-1.7.0 -- S:\SympAkin\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: S:\SympAkin
configfile: pyproject.toml
plugins: anyio-4.16.0, huggingface_hub-2.8.0, platformdirs-4.15.1, cov-7.1.0
collecting ... collected 15 items

ml/tests/test_math_and_ml.py::test_math_reference_log_sum_exp_and_normalization PASSED [  6%]
ml/tests/test_math_and_ml.py::test_math_reference_shannon_entropy_and_eig PASSED [ 13%]
ml/tests/test_math_and_ml.py::test_six_value_presence_semantics_never_conflate_unknown_with_absent PASSED [ 20%]
ml/tests/test_math_and_ml.py::test_property_invariants_200_random_trials PASSED [ 26%]
ml/tests/test_math_and_ml.py::test_leakage_guards_and_simulator_isolation PASSED [ 33%]
ml/tests/test_math_and_ml.py::test_question_eligibility_stopping_and_abstention PASSED [ 40%]
ml/tests/test_math_and_ml.py::test_model_registry_checksum_and_tamper_detection PASSED [ 46%]
backend/tests/test_backend_api_security.py::test_health_version_and_admin_auth PASSED [ 53%]
backend/tests/test_backend_api_security.py::test_e2e_adaptive_interview_with_real_validate_patient PASSED [ 60%]
backend/tests/test_backend_api_security.py::test_safety_escalation_ood_and_contradiction PASSED [ 66%]
backend/tests/test_backend_api_security.py::test_security_injection_payload_limit_and_unknown_fields PASSED [ 73%]
backend/tests/test_backend_api_security.py::test_concurrent_optimistic_locking_and_backup_restore PASSED [ 80%]
backend/tests/test_backend_api_security.py::test_safety_subsystem_failure_fails_closed PASSED [ 86%]
backend/tests/test_backend_api_security.py::test_rate_limiter_session_expiry_and_kg_retrieval PASSED [ 93%]
backend/tests/test_backend_api_security.py::test_next_question_endpoint_validation_errors_and_purge PASSED [100%]

============================= 15 passed in 1.58s ==============================
```
