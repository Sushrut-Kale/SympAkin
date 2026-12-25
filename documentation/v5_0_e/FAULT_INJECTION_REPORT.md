# Fault Injection Report

| Fault Scenario | Observed Status | Findings |
|---|---|---|
| Bad Worker Token / Unreachable Worker | Rule fallback `ok=True`, safety `ok=True` | PASS |
| Corrupted Model Checksum Injection | `status=ARTIFACT_INVALID`, safety preserved `=True` | PASS |
| Slow Engine Timeout (`50ms` limit, `350ms` work) | `status=TIMED_OUT`, caller blocked **`367.28 ms`** | **FAIL (`DEF_02` MEDIUM)** |
| Invalid SQLite DB Path | Explicit exception raised `=True` | PASS |
