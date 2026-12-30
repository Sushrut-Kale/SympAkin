# End-to-End Voice Latency Breakdown
- **ASR (`whisper-small.en` CUDA prompted):** p50=`353.02 ms`, p95=`473.75 ms`, p99=`522.49 ms`.
- **TTS (`piper en_US-ryan-medium` CPU):** short TTFA=`147.02 ms`; **(`kokoro am_michael` CPU):** short TTFA=`1169.8 ms`.
- **Sustained Loopback End-to-End (310s workload):** ASR model p50=`324.77 ms` (p95=`423.51 ms`); TTS model p50=`70.9 ms` (p95=`109.76 ms`).
