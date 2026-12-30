# Phoneme Alignment Selection Report

| Engine | Method | Quality Status | Measured Accuracy |
| :--- | :--- | :--- | :--- |
| **Kokoro-82M** (`am_michael`, `bm_george`, `af_heart`) | ONNX `duration` output tensor via `create_timed()` | `MEASURED_EXACT` | Model-emitted phoneme start/end directly from synthesis graph |
| **Piper** (`en_US-ryan-medium`) | Local eSpeak-NG IPA + silence-valley-anchored 10 ms RMS energy DP | `ALIGNED_APPROXIMATE` | Median `120.0 ms`, p95 `436.0 ms` vs Kokoro ref (`1912` onsets) |

**Decision:** Apache-2.0 **Kokoro `am_michael`** is the default voice; Piper remains an optional fast non-commercial research fallback with honest UI alignment badge.
