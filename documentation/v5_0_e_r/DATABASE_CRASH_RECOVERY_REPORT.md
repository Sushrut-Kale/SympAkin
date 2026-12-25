# Database Restart & Crash Recovery Verification

- **Reopened App/Service On Existing SQLite WAL:** `restored_state_rev_match=True`
- **Idempotent Retry Replay Post-Restart:** `idempotent_retry_after_restart=True`
- **Post-Crash SQLite `PRAGMA integrity_check`:** `True`
