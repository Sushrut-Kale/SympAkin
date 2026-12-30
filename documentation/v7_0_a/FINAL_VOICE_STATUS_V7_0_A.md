# SympAkin V7.0-A Offline Voice Status

- **Candidate:** `SYMPAKIN_OFFLINE_VOICE_V7_0_A_DEV`
- **Classification:** `V7.0-A OFFLINE VOICE ENGINEERING QUALIFIED FOR ADVANCED DOCTOR SPEECH ANIMATION`
- **Generated (UTC):** `2026-12-30T14:31:41Z`
- **Acceptance Gates:** `50/50` V7.0-A engineering gates **PASS** (`0` FAIL); **3** preserved external clinical gates **BLOCKED** (`0/750` clinician NLP reviews, `4` red-flag clinician review rules, `0` prospective clinical trials).
- **Selected ASR:** `openai/whisper-small.en (Safetensors CUDA)` — CUDA prompted medical WER `0.0202`, recall `1.0`, critical-term error `0.0`, p50 `353.02 ms`, p95 `473.75 ms` (RTF `0.1312`); authentic LibriSpeech (50) WER `0.0387`, IndicTTS-EN (25) WER `0.086`. Authentic clinical patient speech remains unavailable (`0` recordings).
- **Selected TTS:** `piper_onnx (en_US-ryan-medium MIT default real-time; kokoro-v1.0 Apache-2.0 selectable)` — Piper short TTFA `147.02 ms`; Kokoro-82M short TTFA `1169.8 ms`.
- **Tests:** Backend/ML/Dataset/NLP `134`, CUDA NLP `7`, Voice `7`, Vitest `27`, Playwright `32/32` PASS.
