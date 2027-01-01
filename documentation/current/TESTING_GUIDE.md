# Testing Guide

Run pytest against `backend/tests ml/tests` using the core environment. In that same environment run `nlp/tests --ignore=nlp/tests/test_v4_0_c_models.py`. Use the neural environment for that excluded file and the speech environment for `voice/tests`. Run `medical_data_repository/10_tests/test_repository.py` in the core environment. Use synthetic sessions and a separate writable data directory. Each suite can outlive a quick smoke test. [Regression records](../../releases/9.1.1rc1/evidence/FINAL_TEST_REPORT.md)
