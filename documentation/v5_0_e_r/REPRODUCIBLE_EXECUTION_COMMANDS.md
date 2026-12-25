# Reproducible Execution Commands (SYMPAKIN V5.0-E-R)

```powershell
# 1. Preserve V5.0-E baseline snapshot, verify frozen layers, & reproduce DEF_01/DEF_02/DEF_03:
S:\SympAkin\.venv\Scripts\python.exe S:\SympAkin\ml\scripts\run_v5_0_e_r_preflight.py

# 2. Run security matrix (55), timeout stress (100+burst), association bridge, conversation (320+230),
#    5-way oracle audit, safety (11) & open-set (10), offline parent+child, perf/concurrency (1..50),
#    DB crash recovery, 100-parity, 30 demos, and 300s sustained workload:
S:\SympAkin\.venv\Scripts\python.exe S:\SympAkin\ml\scripts\run_v5_0_e_r_evaluation.py

# 3. Execute complete regression suite (.venv 17 files + .venv_nlp 1 file) with JUnit XML:
S:\SympAkin\.venv\Scripts\python.exe -m pytest medical_data_repository/10_tests/test_repository.py backend/tests/test_backend_api_security.py backend/tests/test_v3_1_hardening.py backend/tests/test_v5_0_d_multi_engine.py backend/tests/test_v5_0_e_release_qualification.py backend/tests/test_v5_0_e_r_remediation.py ml/tests/test_math_and_ml.py ml/tests/test_v5_0_a_knowledge_engineering.py ml/tests/test_v5_0_b_association_reasoning.py ml/tests/test_v5_0_c_probabilistic_expansion.py ml/tests/test_v5_0_e_evaluation.py nlp/tests/test_nlp_data_pipeline.py nlp/tests/test_v4_0_b_engine.py nlp/tests/test_v4_0_d_hybrid.py nlp/tests/test_v4_0_e_evaluation_and_safety.py nlp/tests/test_v4_0_e_r_remediation.py nlp/tests/test_v4_1_conversation.py -v --tb=short --junitxml=S:\SympAkin\artifacts\evaluation_v5_0_e_r\junit\venv_junit.xml
S:\SympAkin\.venv_nlp\Scripts\python.exe -m pytest nlp/tests/test_v4_0_c_models.py -v --tb=short --junitxml=S:\SympAkin\artifacts\evaluation_v5_0_e_r\junit\venv_nlp_junit.xml

# 4. Generate all 65 deliverables, acceptance gates & checksum manifest:
S:\SympAkin\.venv\Scripts\python.exe S:\SympAkin\ml\scripts\generate_v5_0_e_r_docs.py
```
