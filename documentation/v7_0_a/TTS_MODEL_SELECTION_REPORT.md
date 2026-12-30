# Local Neural TTS Model Selection Report
- Tuned ONNX Runtime `SessionOptions` (`intra_op_num_threads=4..6, allow_spinning=0`):
  - **Piper ONNX (`en_US-ryan-medium`, MIT):** short TTFA `147.02 ms`, med `254.18 ms` (selected real-time default meeting `<1s` budget).
  - **Kokoro-82M ONNX (`am_michael`, `bm_george`, `af_heart`, Apache-2.0):** short TTFA `1169.8 ms`, med `2077.53 ms` (selectable studio profile via `Settings` & `voice_id` auto-routing).
