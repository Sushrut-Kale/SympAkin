# Dual-Environment Runtime Architecture Report
- Option A (unified env): Blocked (`S:/.venv` lacks PyTorch; `S:/.venv_nlp` blocks `pyarrow._parquet` under WDAC).
- Option C (ONNX in `.venv`): `onnxruntime 1.32.0` CPU-only (`['AzureExecutionProvider', 'CPUExecutionProvider']`), no CUDA EP.
- **Selected Option B (Persistent Loopback Authenticated Worker)**: `nlp/worker/nlp_worker_server.py` runs once in `S:/.venv_nlp` (CUDA FP16, bound strictly to `127.0.0.1`, `X-Worker-Token` HMAC auth, `BoundedSemaphore(4)`). Startup `9.24s`, automatic degraded fallback to deterministic `.venv` V4.0-B rules when worker unavailable.
