# Conversational Latency Optimization

- **Root Cause #1 (CPU thread contention):** Kokoro ONNX `intra_op_num_threads=6` on 28-core hybrid CPU was slower than `8` threads (`1,774.2 ms -> 1,184.0 ms` short, `5,658.2 ms -> 3,831.9 ms` multi-sentence: **`-32% to -33%`**).
- **Root Cause #2 (Monolithic TTS):** Sentence-level chunk-0 streaming measured:
```json
{
  "monolithic_full_ms": 2934.76,
  "monolithic_audio_sec": 9.255,
  "streaming_chunk0_ttfa_ms": 898.4,
  "chunk0_audio_sec": 2.389,
  "clause_count": 3,
  "ttfa_speedup_x": 3.27,
  "threads": 8
}
```
