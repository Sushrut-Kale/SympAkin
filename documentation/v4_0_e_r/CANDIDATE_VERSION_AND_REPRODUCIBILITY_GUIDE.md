# `SYMPAKIN_NLP_V4_0_E_R_DEV` Reproducibility Guide
- Run V4.0-E-R remediation + core pytest suites (`42/42`): `S:/SympAkin/.venv/Scripts/python.exe -m pytest nlp/tests/test_v4_0_e_r_remediation.py nlp/tests/test_v4_0_d_hybrid.py nlp/tests/test_v4_0_b_engine.py nlp/tests/test_nlp_data_pipeline.py backend/tests/test_backend_api_security.py backend/tests/test_v3_1_hardening.py`
- Run V4.0-C transformer suite (`7/7`): `S:/SympAkin/.venv_nlp/Scripts/python.exe -m pytest nlp/tests/test_v4_0_c_models.py`
- Run preserved frozen V4.0-D incident snapshot: `S:/SympAkin/.venv/Scripts/python.exe nlp/evaluation/run_frozen_v4_0_d_baseline.py`
- Manifest: `artifacts/nlp_v4_0_e_r/release_manifest/REMEDIATED_RELEASE_MANIFEST.json`
