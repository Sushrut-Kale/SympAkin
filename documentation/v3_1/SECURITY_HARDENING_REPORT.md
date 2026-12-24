# SECURITY HARDENING REPORT

- **Token & Admin Authentication:** Session endpoints require `X-Session-Token` (compared against SHA256 `token_hash` via constant-time compare -> `403` on mismatch/missing). Admin route requires `X-Admin-Key` (`403` on mismatch/missing).
- **Streamed Body Limit (`DEFECT_005`):** Enforced both `Content-Length` check AND `await request.body()` length enforcement on `POST`/`PUT`/`PATCH` blocking chunked/headerless oversized requests (`413 PAYLOAD_TOO_LARGE`).
- **Rate Limiting, CORS, Injection & Security Headers:** Sliding-window per-client limiter (`429`), strict CORS (`allow_credentials=False`), parameterized SQL across SQLite & DuckDB, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-Correlation-ID`.
- **Secret/URL Hygiene:** `0` external cloud AI SDKs found; `0` secrets committed in logs/source; all URLs in `backend/` and `ml/` are strictly loopback (`http://127.0.0.1:3000`, `http://localhost:3000`).
