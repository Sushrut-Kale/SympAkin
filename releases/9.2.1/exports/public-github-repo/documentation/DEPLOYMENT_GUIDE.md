# DEPLOYMENT GUIDE

1. Copy `.env.example` -> `.env` and populate strong random secrets (`SYMPAKIN_ADMIN_KEY`, `SYMPAKIN_ALLOWED_ORIGINS`).
2. Verify V2 frozen snapshot & model checksum: `S:\SympAkin\.venv\Scripts\python.exe -m pytest backend/tests ml/tests -v`.
3. Start Uvicorn behind TLS reverse proxy:
   `S:\SympAkin\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`
4. Schedule periodic SQLite hot backups using `SessionRepository.backup_database()` and `purge_expired_sessions()`.
