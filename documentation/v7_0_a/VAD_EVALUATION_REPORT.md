# Local Voice Activity Detection Evaluation
- `silero_vad_onnx` (`silero_vad.onnx` MIT): speech recall `1.0`, silence rejection `1.0`, 350 ms mid-utterance pause bridged as `1` segment (`batch_40_clips_ms=1187.1 ms`).
- `webrtcvad` (aggressiveness=2): speech recall `1.0`, silence rejection `0.85` (`batch_40_clips_ms=53.5 ms`).
- Primary selector uses `silero_vad_onnx`; push-to-talk always remains available as manual override.
