# BACKEND RELIABILITY & FAULT-TOLERANCE REPORT (PHASE 10)

- **Atomic SQLite WAL Store:** Dedicated transactional database isolated from analytical Parquet/DuckDB (`BEGIN IMMEDIATE`, `busy_timeout=5000`, `schema_migrations`, `backup_database()`).
- **Concurrency & Idempotency:** Optimistic locking (`revision`) blocks concurrent lost updates (`409`); `session_idempotency` safely replays duplicate requests without mutating posterior or revision.
- **Fault Handling:** Corrupted model weights rejected via SHA256 verification (`503`); expired sessions rejected (`410`); unavailable `SafetyScreener` fails closed (`503`).
