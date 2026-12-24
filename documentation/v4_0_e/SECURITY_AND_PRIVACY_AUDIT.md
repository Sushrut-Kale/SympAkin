# Security & Privacy Audit (V4.0-E)
- Verified checks: `{"unrestricted_status_blocks_dense": true, "extra_param_rejected_422": true, "worker_missing_token_401": true, "unrestricted_worker_blocks_ner_encode": true}`.
- Safe Safetensors serialization, zero raw patient text in HTTP worker logs, path-safe local loading, extra Pydantic fields rejected (`422`), session isolation intact.
