# API CONTRACT VERIFICATION

All 12 FastAPI endpoints verified with strict Pydantic schemas (`extra="forbid"` blocking unknown fields `422`):
- **Health & Metadata:** `GET /health/live`, `GET /health/ready`, `GET /api/v1/system/version`, `GET /api/v1/models/status` (`X-Admin-Key` enforced `403`).
- **Assessment Workflow:** `POST /start`, `POST /<built-in function id>/answer` (supporting `expected_revision`, `idempotency_key`, `is_correction`, structured `C`/`M` `possible_values` check `422`), `GET /<built-in function id>/next-question`, `GET /<built-in function id>/state`, `GET /<built-in function id>/differential`, `GET /<built-in function id>/explanation`, `POST /<built-in function id>/finish`, `DELETE /<built-in function id>`.
- **Idempotency Conflict Hardening (`DEFECT_002`):** Verified identical replay returns `idempotent_replay=true`, while reusing an `idempotency_key` with altered payload returns **`409 IDEMPOTENCY_CONFLICT`**.
