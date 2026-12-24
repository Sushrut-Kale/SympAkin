# GPU & CPU Optimization Report
- Worker loads once persistently in `.venv_nlp` on RTX 5050 CUDA FP16 (`93.61 ms` NLP P95), falling back cleanly to CPU FP32 (`142.47 ms`).
- Rejected naive Dynamic INT8 (`-0.1195` F1 degradation) remains permanently disabled (`quantize_int8_cpu=False`). Batched span encoding & assertion reduce worker RPC roundtrips to 1 batch call per turn.
