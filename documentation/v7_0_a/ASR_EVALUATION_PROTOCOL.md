# ASR Benchmark Evaluation Protocol
- Strictly separates authentic human datasets (`LibriSpeech test-clean` n=50 CC-BY-4.0; `SPRINGLab/IndicTTS-English` n=25 CC-BY-4.0) from controlled synthetic engineering audio (`MedClean` n=209 Piper `en_US-lessac-medium`; `MedNoisy` n=40 @ 15 dB SNR).
- `google/fleurs` failed acquisition at HF dataset server HTTP 422; authentic clinical patient speech was unavailable (`0` recordings) and is NEVER fabricated.
