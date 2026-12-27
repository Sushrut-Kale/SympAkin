# Session Continuity, Deletion & SQLite Recovery Report

- Session tokens (`X-Session-Token`), revision locks (`409` on stale revision), and idempotency keys (`session_idempotency`) preserve consistency across room <-> anatomy <-> summary routes and browser reload.
- Explicit deletion cleanly purges SQLite rows (`DELETE /api/v1/assessment/{session_id}`) and navigates back to Reception (`SCEN_37`).
- Both `v6_0_c_e2e_sessions.sqlite3` and `v6_0_c_workload_sessions.sqlite3` returned `PRAGMA integrity_check` = `['ok']` after test completion.
