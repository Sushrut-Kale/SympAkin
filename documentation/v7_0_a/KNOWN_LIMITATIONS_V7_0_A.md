# Known Limitations & External Blockers (V7.0-A)
1. **Authentic patient medical speech unavailable:** ASR medical accuracy (`2.02%` prompted WER) was measured on `209` clean and `40` noisy synthetic utterances (`Piper`), NOT authentic consenting clinical recordings; human LibriSpeech (`3.87%`) and IndicTTS-EN (`8.60%`) measure general/Indian English only. `google/fleurs` failed HF HTTP 422.
2. **WDAC constraint:** Windows WDAC blocked unsigned `ctranslate2` and `ffmpeg.exe`; resolved natively with signed PyTorch Safetensors + ONNX Runtime + PyAV (`av==18.1.1`).
3. **Preliminary lip motion only:** Uses 50 ms amplitude envelope jaw drive (`<=13` existing blendshapes); full 24+ phoneme visemes deferred to V7.0-B.
4. **English-only qualification:** Multilingual UI/API parameters are prepared, but Hindi and Marathi ASR/TTS remain unqualified.
5. **Preserved external clinical blockers:** `0/750` clinician NLP reviews, `4` red-flag rules awaiting clinician sign-off, `0` prospective clinical evaluations. Research prototype only.
