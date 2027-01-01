# SYMPAKIN V3 REST API DOCUMENTATION

- **Base URL:** `/api/v1` | OpenAPI JSON: `/openapi.json` | Docs UI: `/docs`
- **Authentication:**
  - `X-Session-Token`: Required on all `/api/v1/assessment/{session_id}/*` endpoints (issued once on `start`, SHA256-hashed in SQLite).
  - `X-Admin-Key`: Required on protected `/api/v1/models/status` endpoint.
- **Endpoints:**
  1. `GET /health/live` — Liveness probe (`200 OK`).
  2. `GET /health/ready` — Verifies SafetyScreener availability + SQLite `PRAGMA integrity_check`.
  3. `GET /api/v1/system/version` — Backend, dataset snapshot (`V2_FROZEN_2026_12_24`), model, and calibration versions.
  4. `GET /api/v1/models/status` — Protected model manifest & SHA256 checksum (`X-Admin-Key` required).
  5. `POST /api/v1/assessment/start` — Creates session, runs safety screen, returns first EIG question + `session_token`.
  6. `POST /api/v1/assessment/{session_id}/answer` — Submits answer (`PRESENT`/`ABSENT`/`UNKNOWN`/`UNCERTAIN`/`NOT_ASKED`/`NOT_APPLICABLE`) with `expected_revision` & `idempotency_key`.
  7. `GET /api/v1/assessment/{session_id}/next-question` — Returns pending question or stopping state.
  8. `GET /api/v1/assessment/{session_id}/state` — Returns current state, revision, entropy, safety screen, expiry.
  9. `GET /api/v1/assessment/{session_id}/differential` — Returns top-k calibrated benchmark candidates + Tier B KG association context.
  10. `GET /api/v1/assessment/{session_id}/explanation` — Returns per-evidence log-LR support/contradiction/unknown breakdown & EIG trace.
  11. `POST /api/v1/assessment/{session_id}/finish` — User-triggered session termination (`ASSESSMENT_COMPLETE` or `INSUFFICIENT_EVIDENCE`).
  12. `DELETE /api/v1/assessment/{session_id}` — Permanently deletes session record from SQLite.
