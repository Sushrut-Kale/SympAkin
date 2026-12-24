# Transactional Session Consistency Report
- `_apply_atomic_nl_updates` validates all multi-evidence updates upfront in memory, recomputes exact log-posterior cleanly, and commits state, clarifications, loop keys, and EIG next question in ONE SQLite WAL `atomic_update` with revision checks (`409` on stale revision) and SHA256-verified `idempotency_key` replay.
