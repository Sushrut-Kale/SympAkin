# Transaction Consistency Report

- **Idempotency Conflict / Revision Locking:** HTTP `409` on stale/conflicting revision.
- **Session Deletion Cleanup:** `DELETE` returned `200`, subsequent `GET` returned `404`.
- **Sustained SQLite WAL Integrity (`4,431` sessions cycled):** `PRAGMA integrity_check = ok`.
- **Open Vulnerability (`DEF_01`):** `confirm_evidence_batch` allows `action="CONFIRM"` with overridden `presence_status` (`HTTP 200`).
