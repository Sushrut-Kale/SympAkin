# Idempotency & Replay Protection Report

- `CS33_idempotent_retry_no_double_commit`: identical key + request hash returns `idempotent_replay=True` at unchanged revision.
- `CS34_idempotency_key_payload_conflict`: reused key with different body returns HTTP `409`.
- `CS36_replay_already_confirmed` & `CS38_superseded_by_correction_blocked` & `CS41_already_rejected_cannot_confirm`: all return `422`.
- `CS55_idempotent_recovery_after_drop`: client retry after response drop recovers committed response cleanly without duplicate evidence write.
