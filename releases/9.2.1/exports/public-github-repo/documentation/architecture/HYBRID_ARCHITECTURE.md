# Hybrid Cloud–Edge Architecture (9.2.0)

SympAkin separates **presentation** (hosted Vercel frontend or bundled offline frontend), **lightweight public demonstration** (Render Cloud Lite), and **private full AI execution** (Local Companion + Local FastAPI + optional workers on `127.0.0.1`).

## Operating Modes
1. **`CLOUD_LITE`**: Vercel UI + Render 5-package FastAPI service with an illustrative 8-pattern synthetic demo model. Zero restricted datasets, zero personal data storage, heavy AI disabled (`HTTP 501`).
2. **`LOCAL_CORE`**: Local FastAPI + frozen DDXPlus Bayesian model (49 synthetic pathologies) + curated NLP + SQLite + 3D doctor/anatomy.
3. **`LOCAL_FULL`**: `LOCAL_CORE` plus optional isolated workers/model packs (BiomedBERT NLP, Whisper Large V3 Turbo EN ASR, Kokoro EN/HI TTS, Bol Marathi Q8 TTS, IndicTrans2 MT).
4. **`OFFLINE_LOCAL`**: Bundled React dist served same-origin from `http://127.0.0.1:8000/`. Zero internet, Vercel, or Render dependency — **strongest privacy mode**.

## Secure Pairing Protocol (`companion/pairing.py`)
1. Hosted origin calls `POST /api/v1/companion/pairing/start` (validated against exact `SYMPAKIN_ALLOWED_PAIRING_ORIGINS` allowlist and loopback `Host` header — no wildcards, no DNS rebinding).
2. Companion generates a single-use 8-character approval code (120 s TTL) and prints it **only** in the local console.
3. User types the code into `/connect`; `POST /api/v1/companion/pairing/complete` validates code (constant-time `hmac.compare_digest`), origin match, major version match, and rate limit (10/min).
4. Companion returns a scoped memory-only token (`spc_*`, 1 hr TTL, revoked on `/disconnect`, never stored in `localStorage`).
5. On disconnect, the frontend **pauses** the consultation and **never** falls back silently to Cloud Lite.

## Capability Registry (`backend/app/system/capabilities.py`)
Both Cloud Lite and Local backends serve `GET /api/v1/system/capabilities` with 20 standardized capabilities across 8 statuses (`available`, `unavailable`, `loading`, `restricted`, `requires_installation`, `hardware_unsupported`, `license_restricted`, `temporarily_failed`).
