# Atomic Transaction & Rollback Verification

- `CS26_mixed_valid_and_override_atomic`: mixed batch aborted completely (`0` partial commits, `revision` unchanged).
- `CS51_db_failure_atomic_rollback`: simulated `RuntimeError` inside `atomic_update` rolled back cleanly (`observed_evidence_count=0`, `revision=1`).
- `CS44_expired_proposal_blocked_no_rev_bump`: expired proposals fail validation without advancing session revision.
