# Local TTS Implementation Report
- Implemented in `voice/tts/tts_engine.py` (`KokoroTtsEngine`, `PiperTtsEngine`).
- Enforces `<=1500` char bound, sentence segmentation with `140–160 ms` pauses, bounded speech rate (`0.75x–1.35x`), cooperative cancellation, proportional `sentence_timings`, and 50 ms RMS `envelope_50ms` computation.
