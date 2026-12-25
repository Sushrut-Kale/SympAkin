# Session Persistence Report
All V4.1 dialogue state (`conversation`) persists inside the single SQLite WAL `assessment_sessions.payload_json` column committed atomically with `revision` locking and `session_idempotency`.
