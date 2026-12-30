# Kokoro Alignment Report

`kokoro-v1.0.onnx` exposes a real `'duration'` output tensor alongside `'waveform'`. `KokoroTtsEngine` calls `Kokoro.create_timed(...)`, converting emitted `Timing(phoneme, start, end)` spans via `align_kokoro_timings()` into validated `SpeechAnimationTimeline` v1.0.0 (`MEASURED_EXACT`).
- **Voices validated:** `am_michael` (`p50=1150.34 ms`), `bm_george` (`p50=1166.32 ms`), `af_heart` (`p50=1117.32 ms`).
- **License:** Apache-2.0 for model weights and voice embeddings.
