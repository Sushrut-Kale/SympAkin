# V7.0-A Offline Voice Architecture
- **Frontend (`frontend/src/features/voice/`):** `audioCapture.ts` (Web Audio PCM16 WAV encoder with `echoCancellation: true`), `VoiceControlsPanel.tsx` (waveform, timer, Stage-A transcript review), `VoicePlaybackBar.tsx` (TTS playback, `envelope_50ms` jaw animation, captions, speed/mute/stop/replay).
- **Main Backend (`backend/app/api/v1/routes.py`):** 5 versioned endpoints enforcing `X-Session-Token` ownership and zero Stage-A evidence mutation, forwarding inference cleanly over loopback to `voice_worker_server.py`.
- **Isolated Speech Environment (`.venv_voice` Python 3.11.9):** Required because Windows WDAC blocked `ctranslate2._ext`; PyTorch `2.11.0+cu128` Safetensors + ONNX Runtime `1.32.0` (`kokoro-onnx`, `piper-tts`, `silero-vad`) passed WDAC.
