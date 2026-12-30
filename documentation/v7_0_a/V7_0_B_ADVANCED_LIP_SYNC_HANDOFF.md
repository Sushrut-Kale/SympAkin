# V7.0-B Advanced Lip-Sync & Multilingual Speech Handoff
- **Verified Baseline:** `SYMPAKIN_OFFLINE_VOICE_V7_0_A_DEV` (`50/50` engineering gates PASS; `148` Python + `27` Vitest + `32` E2E tests PASS).
- **Available Inputs from V7.0-A:** `/api/v1/voice/synthesize` returns `utterance_id`, `duration_seconds`, `sentence_timings`, and `envelope_50ms` directly ready for V7.0-B forced phoneme alignment / Rhubarb / Oculus-style 15-viseme GLB blendshape morphing without changing backend contracts or safety state machines.
- **Next Objectives (V7.0-B+):** Add 11+ articulation morph targets to doctor GLB, compute real phoneme timings per utterance, benchmark GPU facial rig cost, and qualify Hindi/Marathi local models cleanly.
