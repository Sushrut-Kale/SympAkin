# V7.0-A Offline Voice & Speech Synthesis Handoff

- **Predecessor Release:** `SYMPAKIN_VIRTUAL_HOSPITAL_V6_0_C_DEV` (`V6.0-C PREMIUM VIRTUAL HOSPITAL OPERATIONAL WITH DOCUMENTED LIMITATIONS`).
- **Voice UI & Contracts Ready (`frontend/src/features/voice/contracts.ts` & `src/stores/voiceStore.ts`):**
  - Explicit `Voice (V7.0)` button disabled cleanly with tooltip disclosure and zero automatic microphone prompts.
  - `OFFLINE_VOICE_CONTRACT` enforces `LOCAL_OFFLINE_ONLY` ASR & TTS, with measured GPU VRAM headroom (`6836 MB` free out of `8,151 MB` during full WebGL+PyTorch workload).
- **Lip-Sync Morph Gap Analysis:** Doctor rig provides `13` base morph targets (`eyeBlinkLeft`, `eyeBlinkRight`, `jawOpen`, `mouthSmile`, `browInnerUp`, `browDownLeft`, `browDownRight`, `eyeLookInLeft`, `eyeLookOutRight`, `viseme_aa`, `viseme_oh`, `viseme_ee`, `viseme_sil`); `11` additional phoneme/lip shapes (`viseme_PP`..`mouthPucker`) are enumerated in `MISSING_SPEECH_ARTICULATION_TARGETS` for V7.0-B.
