# 310-Second Sustained Mixed Voice Workload Report
- Ran `310 s` across `58` full voice+NLP+anatomy cycles (`0` page errors, `0` HTTP errors, `SQLite PRAGMA integrity_check=['ok']`).
- RSS bounded cleanly: start `7042.49 MB` -> end `4033.38 MB` (max `7760.27 MB`); GPU VRAM steady ~`2329 MB`.
- Also surfaced `184` browser CSP console warnings on `blob:` `<audio>` URLs during that run, fixed immediately via `media-src 'self' blob:;` in `frontend/index.html` and re-verified `0` CSP errors in `v7_0_a_voice_complete.spec.ts`.
