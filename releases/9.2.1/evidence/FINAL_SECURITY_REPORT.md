# Security, privacy, and licensing report (9.1.1rc1)

- Confirmation-first staging enforced across legacy and conversation routes; missing proposal HMAC tags rejected.
- Atomic key initialization, startup expiry purge, token-preserving delete failure handling, route-template logging, CSP with local WASM, strict loopback binding, sliding-window rate limiter (`120/min` default, confirmed with HTTP 429 during profiling).
- Offline audit: **231 samples (239.77 s)** across full backend + voice worker with **0 non-loopback connections**, plus 0 external origins across core, voice, and workload browsers.
- **License audit (`FINAL_LICENSE_REGISTRY.csv`, 918 entries)**: verified local license files for SIDER (`CC-BY-NC-SA-4.0`), MedQuAD (`CC-BY-4.0`), MTS-Dialog (`CC-BY-4.0`), NCBI Disease (`U.S. Government Public Domain`), `kokoro-onnx` (`MIT`), and `webgl-constants` (`MIT`). Unresolved dataset rights remain transparently marked (`healthsearchqa`, `meddialog_en`, `meddialog_cn`). Copyleft packages flagged prior to any commercial/public redistribution: `pymupdf` (AGPL-3.0 dual or commercial), `phonemizer` (GPLv3+), and `piper-tts` (GPL-3.0-or-later).
- Local SQLite may store free-text complaints and observations until deletion or expiry; exports and backups have independent retention.
