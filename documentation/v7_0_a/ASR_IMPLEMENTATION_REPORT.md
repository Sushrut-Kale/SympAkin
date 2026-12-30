# Local ASR Implementation Report
- Implemented in `voice/stt/whisper_engine.py` (`LocalWhisperEngine`).
- Supports validated WAV/PCM/OGG/WebM/FLAC decoding, silence guard (`rms < 1e-4`), timestamped long-form fallback (`dur > 28s`), cooperative `threading.Event` cancellation, optional medical symptom biasing (`SYMPTOM_BIAS_PROMPT`), and explicit raw-acoustic-only `confidence_note`.
