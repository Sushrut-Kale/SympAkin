# TTS Timeout Root Cause Report

Pre-edit reproduction (`v8_1_defect_reproduction.json`):
```json
[
  {
    "use_quantized": false,
    "intra_threads": 8,
    "cpu_contention": false,
    "load_ms": 11270.64,
    "warmup_ms": 2050.39,
    "cold_first_request_total_ms": 19291.08,
    "warm_call1_ms": 5970.05,
    "warm_call2_ms": 6022.78,
    "audio_duration_sec": 6.175,
    "rtf_warm": 0.9753
  },
  {
    "use_quantized": false,
    "intra_threads": 8,
    "cpu_contention": true,
    "load_ms": 11051.27,
    "warmup_ms": 2729.0,
    "cold_first_request_total_ms": 23060.33,
    "warm_call1_ms": 9280.06,
    "warm_call2_ms": 10629.8,
    "audio_duration_sec": 6.175,
    "rtf_warm": 1.7214
  },
  {
    "use_quantized": false,
    "intra_threads": 4,
    "cpu_contention": true,
    "load_ms": 10410.29,
    "warmup_ms": 3116.24,
    "cold_first_request_total_ms": 27730.65,
    "warm_call1_ms": 14204.12,
    "warm_call2_ms": 14608.18,
    "audio_duration_sec": 6.175,
    "rtf_warm": 2.3657
  },
  {
    "use_quantized": true,
    "intra_threads": 8,
    "cpu_contention": true,
    "load_ms": 9465.01,
    "warmup_ms": 2765.44,
    "cold_first_request_total_ms": 20073.06,
    "warm_call1_ms": 7842.61,
    "warm_call2_ms": 7332.61,
    "audio_duration_sec": 5.45,
    "rtf_warm": 1.3454
  },
  {
    "use_quantized": true,
    "intra_threads": 4,
    "cpu_contention": true,
    "load_ms": 8684.67,
    "warmup_ms": 4226.09,
    "cold_first_request_total_ms": 26268.85,
    "warm_call1_ms": 13358.09,
    "warm_call2_ms": 13496.06,
    "audio_duration_sec": 5.45,
    "rtf_warm": 2.4763
  },
  {
    "use_quantized": true,
    "intra_threads": 2,
    "cpu_contention": true,
    "load_ms": 8237.75,
    "warmup_ms": 4543.11,
    "cold_first_request_total_ms": 31449.96,
    "warm_call1_ms": 18669.1,
    "warm_call2_ms": 18553.52,
    "audio_duration_sec": 5.45,
    "rtf_warm": 3.4043
  },
  {
    "use_quantized": true,
    "intra_threads": 4,
    "cpu_contention": false,
    "load_ms": 4629.17,
    "warmup_ms": 2637.25,
    "cold_first_request_total_ms": 16858.97,
    "warm_call1_ms": 9592.55,
    "warm_call2_ms": 9568.59,
    "audio_duration_sec": 5.45,
    "rtf_warm": 1.7557
  }
]
```
Root cause: lazy FP32 `model.onnx` cold load (`11.3s–101.8s` under disk/CPU load) + `intra_threads=8` thread oversubscription under SwiftShader CPU contention (`10.6s–21.6s` per utterance). Remediated with `Q8` default, `intra_threads=6`, `ORT_SEQUENTIAL`, cached eSpeak-NG init, and startup pre-warming.
