# SympAkin V9.1.0 — Security & Privacy Qualification Report

Verified: `2026-12-31T15:25:22.029793+00:00`

- **Loopback-only binding**: `127.0.0.1` enforced.
- **OS-level offline audit**: `0` external non-loopback connections verified via `netstat` across 2 independent relocation runs (`OS_LEVEL_OFFLINE_AUDIT.json`).
- **Session ownership & HMAC**: `X-Session-Token` required; invalid session returns `404`/`401`; proposal HMAC key stored outside immutable source in `SYMPAKIN_DATA_DIR`.
- **Rate limiting**: Default `120` requests/minute preserved.
- **Privacy-safe diagnostics**: Zero patient text or transcripts in `/api/v1/system/about` or diagnostics export.
- **No credentials**: Zero hardcoded secrets or external API keys in distributed packages.
