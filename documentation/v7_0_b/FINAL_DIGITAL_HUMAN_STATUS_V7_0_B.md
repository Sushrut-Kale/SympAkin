# SympAkin V7.0-B Final Digital Human Status

- **Candidate ID:** `SYMPAKIN_DIGITAL_HUMAN_V7_0_B_DEV`
- **Classification:** `V7.0-B ADVANCED DIGITAL HUMAN OPERATIONAL WITH DOCUMENTED LIMITATIONS`
- **Generated:** `2026-12-30T17:23:24Z`
- **Engineering Gates:** **50/50 PASS**, **0/50 FAIL**
- **External Clinical Blockers Preserved:** **3 BLOCKED** (`GATE_57`, `GATE_58`, `GATE_59`)
- **Default Doctor Voice:** `am_michael` (`hexgrad/Kokoro-82M`, **Apache-2.0**, `MEASURED_EXACT` ONNX duration tensor)

## Measured Highlights
- **3D Rig:** 163 bones, 60 body morph targets (15 English visemes + 45 ARKit-subset controls), 9 lower-teeth morphs, 17 animation clips, monotonic LODs (`{'doctor_primary.glb': 64862, 'doctor_lod1.glb': 51473, 'doctor_lod2.glb': 40020}`).
- **Lip Sync:** 108 unique utterances (126 runs), `15/15` viseme coverage, `1.0` bilabial preservation, `0.0 ms` audio-clock drift, `0` invalid morphs.
- **DP Aligner vs Kokoro Reference (`1,912` onsets):** median `120.0 ms`, p95 `436.0 ms` (explaining why Piper is honestly marked `ALIGNED_APPROXIMATE`).
- **Live Browser E2E:** `42/42` PASS, `0` CSP errors, `0` page errors, `0` external requests.
- **Sustained Final-Build Workload:** `647.7s`, `134` cycles, `csp_console_errors=0`, SQLite integrity `['ok']`.
- **Offline Verification:** `offline_verified=True` (Whisper + Kokoro + Piper eSpeak-NG + CUDA NLP sandboxed).
- **Demo MP4:** `S:\SympAkin\artifacts\digital_human_v7_0_b\recordings\v7_0_b_digital_human_demo.mp4` (`179.88s`, `6014381 bytes`, h264+aac).

## Explicit Honesty & Scope Boundaries
SympAkin remains an **offline medical research prototype**. Realistic appearance, natural voice, and phoneme synchronization do **not** imply clinical validation or diagnostic competence. No authentic human patient speech recordings (`0`) and no independent human visual QA panel sign-off were claimed.
