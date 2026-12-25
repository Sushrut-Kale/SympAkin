# Final Automated Test Report V5.0-E

| Environment / Suite | Total | Passed | Failed | Skipped | JUnit XML |
|---|---|---|---|---|---|
| `.venv` (16 files: V2 + Backend + V3.1 + V4.0-B..V4.1 + V5.0-A..V5.0-E) | `119` | `118` | `1` | `0` | `artifacts/evaluation_v5_0_e/junit/venv_junit.xml` |
| `.venv_nlp` (`nlp/tests/test_v4_0_c_models.py`) | `7` | `7` | `0` | `0` | `artifacts/evaluation_v5_0_e/junit/venv_nlp_junit.xml` |
| **Combined Total (17 test files)** | **`126`** | **`125`** | **`1`** | **`0`** | `test_results_v5_0_e.json` |

## Failing Test Details
- `backend.tests.test_v5_0_e_release_qualification::test_confirmation_immutability_polarity_override_strict_gate` (`failure`): `AssertionError: DEF_01 CRITICAL BUG: CONFIRM action accepted mutated polarity ABSENT (HTTP 200)
assert 200 in (400, 422)
 +  where 200 = <Response [200 OK]>.status_code`
