# TTS Quantization Report (Bol Marathi FP32 vs Q8)

Fixed `model_q8.onnx` `ValueError` by dynamically inspecting ONNX input names (`ref_s` vs `style`, optional `speed`). Measured:
```json
{
  "phrase": "\u0928\u092e\u0938\u094d\u0915\u093e\u0930. \u092e\u0932\u093e \u0924\u093e\u092a, \u0916\u094b\u0915\u0932\u093e \u0906\u0923\u093f \u0909\u091c\u0935\u094d\u092f\u093e \u0917\u0941\u0921\u0918\u094d\u092f\u093e\u0924 \u0926\u0941\u0916\u0924\u0902\u092f. \u0936\u094d\u0935\u093e\u0938 \u0918\u0947\u0924\u093e \u092f\u0947\u0924 \u0928\u093e\u0939\u0940.",
  "fp32": {
    "engine": "bol_tts_marathi_fp32",
    "latency_ms": 2936.62,
    "duration_seconds": 8.155,
    "rtf": 0.3601,
    "diagnostics": {
      "quantized_q8": false,
      "bos_eos_stripped": true,
      "style_input_key": "style",
      "supports_speed_input": true,
      "speed_ignored_if_unsupported": false
    },
    "model_bytes": 325500108
  },
  "q8": {
    "engine": "bol_tts_marathi_q8",
    "latency_ms": 2616.91,
    "duration_seconds": 7.53,
    "rtf": 0.3475,
    "diagnostics": {
      "quantized_q8": true,
      "bos_eos_stripped": true,
      "style_input_key": "ref_s",
      "supports_speed_input": false,
      "speed_ignored_if_unsupported": false
    },
    "model_bytes": 283189621
  },
  "speedup_pct": 10.89,
  "size_reduction_pct": 13.0
}
```
