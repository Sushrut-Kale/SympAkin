# Fallback & Degraded Operation Report
- Explicit states: `HYBRID_READY`, `RULE_ONLY_READY`, `MODEL_LOADING`, `MODEL_UNAVAILABLE`, `TERMINOLOGY_UNAVAILABLE`, `SAFETY_UNAVAILABLE`, `DEGRADED`, `FAILED`.
- Simulated worker unreachable cleanly produced `runtime_state = DEGRADED` with deterministic rules preserved (`worker_unreachable_graceful_degraded = True`).
