# FAULT INJECTION VERIFICATION REPORT

| Fault Scenario Injected | Verified System Response | Status |
| --- | --- | --- |
| Safety subsystem unavailable (`initialized=False`) | `503 SAFETY_SUBSYSTEM_UNAVAILABLE` (fail-closed) | PASS |
| Missing/corrupt DuckDB Parquet (`duckdb.IOException`) | Controlled `RepositoryUnavailableError` (mapped to `503`, not raw `500`) | PASS |
| Corrupt SQLite database header | Controlled `RepositoryUnavailableError` (mapped to `503`) | PASS |
| Model weight SHA256 tamper / missing manifest | `ModelCompatibilityError` blocks startup cleanly | PASS |
| Headerless chunked body exceeding `max_body_bytes` | `413 PAYLOAD_TOO_LARGE` | PASS |
| Reused `idempotency_key` with altered payload | `409 IDEMPOTENCY_CONFLICT` | PASS |
| Invalid `value` for categorical/multi-choice evidence | `422 INVALID_INPUT` | PASS |
| Stale `expected_revision` / Expired TTL | `409 OPTIMISTIC_CONCURRENCY_CONFLICT` / `410 SESSION_EXPIRED` | PASS |
