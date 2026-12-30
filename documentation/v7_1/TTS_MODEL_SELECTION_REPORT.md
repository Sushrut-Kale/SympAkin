# TTS Model Selection Report

- **English:** Kokoro-82M (`am_michael`/`bm_george`/`af_heart`, Apache-2.0)
- **Hindi:** Kokoro-82M built-in Hindi (`hm_omega`/`hf_alpha`, Apache-2.0) + Piper `hi_IN-rohan-medium` (IITM IndicTTS research license)
- **Marathi + Minglish:** `shreyask/bol-tts-marathi-onnx` (`mm_vivek`/`mf_asha`, Apache-2.0 FP32 & Q8) + Piper `mr_IN-google-medium` (CC-BY-SA-4.0)

```json
{
  "en_streaming_comparison": {
    "monolithic_full_ms": 2934.76,
    "monolithic_audio_sec": 9.255,
    "streaming_chunk0_ttfa_ms": 898.4,
    "chunk0_audio_sec": 2.389,
    "clause_count": 3,
    "ttfa_speedup_x": 3.27,
    "threads": 8
  },
  "hindi_kokoro_hm_omega": {
    "license": "Apache-2.0",
    "alignment_status": "MODEL_DERIVED_DURATION",
    "utterances": 4,
    "p50_latency_ms": 1634.49,
    "mean_rtf": 0.3717,
    "distinct_visemes_covered": 14,
    "visemes": [
      "viseme_CH",
      "viseme_DD",
      "viseme_E",
      "viseme_FF",
      "viseme_I",
      "viseme_O",
      "viseme_PP",
      "viseme_RR",
      "viseme_SS",
      "viseme_U",
      "viseme_aa",
      "viseme_kk",
      "viseme_nn",
      "viseme_sil"
    ]
  },
  "marathi_bol_fp32": {
    "license": "Apache-2.0 (bol-tts-marathi-onnx; Rasa/IndicVoices-R/IndicTTS_Marathi)",
    "alignment_status": "MODEL_DERIVED_DURATION",
    "quantized_q8": false,
    "utterances": 4,
    "p50_latency_ms": 1368.77,
    "mean_rtf": 0.28,
    "distinct_visemes_covered": 14,
    "visemes": [
      "viseme_CH",
      "viseme_DD",
      "viseme_E",
      "viseme_FF",
      "viseme_I",
      "viseme_O",
      "viseme_PP",
      "viseme_RR",
      "viseme_SS",
      "viseme_U",
      "viseme_aa",
      "viseme_kk",
      "viseme_nn",
      "viseme_sil"
    ]
  },
  "marathi_bol_q8": {
    "error": "ValueError: Required inputs (['ref_s']) are missing from input feed (['input_ids', 'style', 'speed'])."
  },
  "piper_hi_rohan": {
    "license": "IITM IndicTTS license",
    "latency_ms": 192.26,
    "audio_sec": 3.03,
    "rtf": 0.0635
  },
  "piper_mr_google": {
    "license": "CC-BY-SA-4.0 (OpenSLR 64)",
    "latency_ms": 130.84,
    "audio_sec": 3.204,
    "rtf": 0.0408
  }
}
```
