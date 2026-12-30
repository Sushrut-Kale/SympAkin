# Speech Recognition Model Selection Report
- Benchmarked 5 CUDA Safetensors models + 1 CPU baseline (`whisper-small.en_cpu` p50=`9395.96 ms`).
- **Winner:** `whisper-small.en` (CUDA fp16, `548.47 MB` VRAM, `2.02%` prompted medical WER, `100%` concept precision & recall, `0.0%` critical-term error rate, `0.086` IndicTTS WER, `353.02 ms` p50 / `473.75 ms` p95).
- Single-pass greedy decoding bypassed `transformers` `generate_with_fallback` overhead, reducing median CUDA latency from `>1000 ms` to `337–353 ms`.
