# DATABASE & STORAGE SCHEMA ARCHITECTURE

1. **Transactional Session Database (`SQLite WAL`):**
   - `schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT)`
   - `assessment_sessions(session_id TEXT PRIMARY KEY, token_hash TEXT, state TEXT, revision INTEGER, model_version TEXT, dataset_version TEXT, payload_json TEXT, created_at TEXT, updated_at TEXT, expires_at TEXT)` + `idx_sessions_expires`
   - `session_idempotency(session_id TEXT, idempotency_key TEXT, response_json TEXT, created_at TEXT, PRIMARY KEY(session_id, idempotency_key))`
2. **Analytical Medical Knowledge Store (Read-Only Parquet + DuckDB):**
   - `05_integrated/research_ready_core/*.parquet` (`44.27M` records across 12 canonical tables including `disease_research_eligibility.parquet`).
   - Queried exclusively with parameterized DuckDB column projections (`LIMIT`, `WHERE`) — never mutated by backend API requests.
