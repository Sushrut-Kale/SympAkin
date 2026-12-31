"""Phase 9-10 Session Repository: Transactional SQLite WAL store isolated from DuckDB research data."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.app.core.exceptions import (
    IdempotencyConflictError,
    OptimisticConcurrencyError,
    RepositoryUnavailableError,
    SessionExpiredError,
    SessionNotFoundError,
    SessionOwnershipError,
)


SCHEMA_VERSION = 2

MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS assessment_sessions (
            session_id TEXT PRIMARY KEY,
            token_hash TEXT NOT NULL,
            state TEXT NOT NULL,
            revision INTEGER NOT NULL,
            model_version TEXT NOT NULL,
            dataset_version TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_expires ON assessment_sessions (expires_at);
        CREATE TABLE IF NOT EXISTS session_idempotency (
            session_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL,
            response_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (session_id, idempotency_key),
            FOREIGN KEY (session_id) REFERENCES assessment_sessions(session_id) ON DELETE CASCADE
        );
        """,
    ),
    (
        2,
        """
        ALTER TABLE session_idempotency ADD COLUMN request_hash TEXT NOT NULL DEFAULT '';
        """,
    ),
]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class SessionRepository:
    """Thread-safe parameterized SQLite transactional session repository."""

    def __init__(self, db_path: Path, ttl_seconds: int = 3600, timeout_seconds: float = 10.0) -> None:
        self.db_path = db_path
        self.ttl_seconds = ttl_seconds
        self.timeout_seconds = timeout_seconds
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._apply_migrations()

    def _connect(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(str(self.db_path), timeout=self.timeout_seconds, isolation_level=None)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA busy_timeout=5000;")
            return conn
        except sqlite3.Error as exc:
            raise RepositoryUnavailableError(f"Session database unavailable: {type(exc).__name__}") from exc

    def _apply_migrations(self) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);"
            )
            cur = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations;")
            cur_ver = int(cur.fetchone()[0])
            for ver, sql in MIGRATIONS:
                if ver > cur_ver:
                    for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
                        conn.execute(stmt)
                    conn.execute(
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                        (ver, _fmt(_utc_now())),
                    )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def check_integrity(self) -> bool:
        conn = self._connect()
        try:
            res = conn.execute("PRAGMA integrity_check;").fetchone()
            return bool(res and res[0] == "ok")
        except sqlite3.Error as exc:
            raise RepositoryUnavailableError(f"Session database integrity check failed: {type(exc).__name__}") from exc
        finally:
            conn.close()

    def backup_database(self, backup_path: Path) -> Path:
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        dst = sqlite3.connect(str(backup_path))
        try:
            conn.backup(dst)
        finally:
            dst.close()
            conn.close()
        return backup_path

    def create_session(
        self,
        model_version: str,
        dataset_version: str,
        state: str,
        payload: dict[str, Any],
        session_id_override: str | None = None,
    ) -> tuple[str, str, dict[str, Any]]:
        session_id = session_id_override or ("sess_" + secrets.token_urlsafe(16))
        raw_token = secrets.token_urlsafe(32)
        tok_h = hash_token(raw_token)
        now = _utc_now()
        exp = now + timedelta(seconds=self.ttl_seconds)
        now_s, exp_s = _fmt(now), _fmt(exp)

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                """
                INSERT INTO assessment_sessions
                (session_id, token_hash, state, revision, model_version, dataset_version, payload_json, created_at, updated_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (session_id, tok_h, state, 1, model_version, dataset_version, json.dumps(payload), now_s, now_s, exp_s),
            )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

        meta = {"session_id": session_id, "state": state, "revision": 1, "created_at": now_s, "updated_at": now_s, "expires_at": exp_s}
        return session_id, raw_token, meta

    def get_session(self, session_id: str, session_token: str) -> dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT session_id, token_hash, state, revision, model_version, dataset_version,
                       payload_json, created_at, updated_at, expires_at
                FROM assessment_sessions WHERE session_id = ?;
                """,
                (session_id,),
            ).fetchone()
        finally:
            conn.close()

        if not row:
            raise SessionNotFoundError(session_id)
        if not hmac.compare_digest(row[1], hash_token(session_token)):
            raise SessionOwnershipError()

        exp_dt = datetime.strptime(row[9], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if _utc_now() > exp_dt:
            raise SessionExpiredError(session_id)

        return {
            "session_id": row[0],
            "state": row[2],
            "revision": int(row[3]),
            "model_version": row[4],
            "dataset_version": row[5],
            "payload": json.loads(row[6]),
            "created_at": row[7],
            "updated_at": row[8],
            "expires_at": row[9],
        }

    def check_idempotency(
        self, session_id: str, idempotency_key: str, request_hash: str | None = None
    ) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT response_json, request_hash FROM session_idempotency WHERE session_id = ? AND idempotency_key = ?;",
                (session_id, idempotency_key),
            ).fetchone()
            if not row:
                return None
            stored_hash = str(row[1] or "")
            if request_hash is not None and stored_hash and stored_hash != request_hash:
                raise IdempotencyConflictError(idempotency_key)
            return json.loads(row[0])
        except sqlite3.Error as exc:
            raise RepositoryUnavailableError(f"Session idempotency lookup failed: {type(exc).__name__}") from exc
        finally:
            conn.close()

    def atomic_update(
        self,
        session_id: str,
        expected_revision: int,
        new_state: str,
        new_payload: dict[str, Any],
        idempotency_key: str | None = None,
        idempotent_response: dict[str, Any] | None = None,
        request_hash: str = "",
    ) -> dict[str, Any]:
        now_s = _fmt(_utc_now())
        new_rev = expected_revision + 1
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute(
                """
                UPDATE assessment_sessions
                SET state = ?, revision = ?, payload_json = ?, updated_at = ?
                WHERE session_id = ? AND revision = ?;
                """,
                (new_state, new_rev, json.dumps(new_payload), now_s, session_id, expected_revision),
            )
            if cur.rowcount != 1:
                conn.execute("ROLLBACK;")
                raise OptimisticConcurrencyError(expected_revision)

            if idempotency_key and idempotent_response is not None:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO session_idempotency (session_id, idempotency_key, response_json, created_at, request_hash)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (session_id, idempotency_key, json.dumps(idempotent_response), now_s, request_hash),
                )
            conn.execute("COMMIT;")
        except OptimisticConcurrencyError:
            raise
        except sqlite3.Error as exc:
            conn.execute("ROLLBACK;")
            raise RepositoryUnavailableError(f"Session write failed: {type(exc).__name__}") from exc
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

        return {"revision": new_rev, "updated_at": now_s, "state": new_state}

    def update_payload_only(self, session_id: str, new_payload: dict[str, Any]) -> None:
        """Persist non-clinical session metadata (e.g., language preferences) without bumping clinical revision."""
        now_s = _fmt(_utc_now())
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                "UPDATE assessment_sessions SET payload_json = ?, updated_at = ? WHERE session_id = ?;",
                (json.dumps(new_payload), now_s, session_id),
            )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def delete_session(self, session_id: str, session_token: str) -> None:
        _ = self.get_session(session_id, session_token)
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute("DELETE FROM assessment_sessions WHERE session_id = ?;", (session_id,))
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def purge_expired_sessions(self) -> int:
        now_s = _fmt(_utc_now())
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute("DELETE FROM assessment_sessions WHERE expires_at < ?;", (now_s,))
            deleted = cur.rowcount
            conn.execute("COMMIT;")
            return int(deleted)
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()
