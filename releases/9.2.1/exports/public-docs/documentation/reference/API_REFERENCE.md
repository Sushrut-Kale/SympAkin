# API Reference (SympAkin 9.2.0)

Full Local Core OpenAPI specification is captured at [`../../releases/9.1.1rc1/evidence/openapi.json`](../../releases/9.1.1rc1/evidence/openapi.json). Below are the new **9.2.0 Hybrid Cloud–Edge** endpoints added on top of the 53 existing routes.

## System Capabilities (Cloud Lite & Local)
- `GET /api/v1/system/capabilities` — Returns the 20-capability registry, `operating_mode`, `execution_profile`, and privacy-safe hardware summary (omitted on Cloud Lite).

## Cloud Lite Endpoints (`backend/cloud_lite/app.py`)
- `GET /health/live` · `GET /health/ready` · `GET /api/v1/system/version`
- `GET /api/v1/cloud/scenarios` — Predefined synthetic research scenarios.
- `POST /api/v1/conversation/start` — Creates ephemeral demo session (`max_sessions=100`, `TTL=900s`).
- `POST /api/v1/conversation/{session_id}/message` — HMAC-verified `CONFIRM`/`REJECT`, `expected_revision` (`409`), `question_answer` (`UNKNOWN`/`UNCERTAIN`/`PRESENT`/`ABSENT`), free-text staging, safety screen.
- `GET /api/v1/conversation/{session_id}/state` · `GET .../summary` · `POST .../pause` · `POST .../resume` · `POST .../finish` · `DELETE .../conversation/{session_id}`.
- `POST /api/v1/voice/*` · `POST /api/v1/reasoning/preview` — Explicitly return `501 CLOUD_LITE_UNSUPPORTED`.

## Local Companion Pairing Endpoints (`companion/pairing.py`, Local Only)
- `GET /api/v1/companion/health` — Loopback Host-validated health check.
- `GET /api/v1/companion/version` — Engine version & protocol version (`1.0`).
- `GET /api/v1/companion/status` — Minimal unauthenticated discovery or authenticated paired status.
- `GET /api/v1/companion/capabilities` — Requires `X-Companion-Token` for cross-origin requests.
- `POST /api/v1/companion/pairing/start` — Exact `Origin` allowlist + loopback `Host` check + rate limit (`10/min`); prints single-use 8-char code to local console (`120s` TTL).
- `POST /api/v1/companion/pairing/complete` — Constant-time code validation, origin match, major version match (`409`), replay prevention (`409`); issues memory-only `spc_*` token (`1 hr` TTL).
- `POST /api/v1/companion/disconnect` — Revokes active pairing token.
