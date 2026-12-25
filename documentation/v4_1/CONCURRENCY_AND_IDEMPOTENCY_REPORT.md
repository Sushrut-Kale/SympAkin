# Concurrency & Idempotency Report
- Tested 1/5/10/20 concurrent hybrid multi-turn sessions (`20-conc QPS=13.14, p95=1418.64 ms`).
- Verified idempotent replay (`idempotent_replay=True`), conflicting payload HTTP 409, and stale revision HTTP 409.
