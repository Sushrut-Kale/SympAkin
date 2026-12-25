# Frontend HTTP Error Handling & Loading State Contract

| HTTP Code | `error_code` / Cause | Required Frontend Behavior |
|---|---|---|
| `401` / `403` | `ADMIN_AUTH_FAILED` / `SESSION_OWNERSHIP_FAILED` | Clear stale token; prompt session restart |
| `404` | `SESSION_NOT_FOUND` | Handle expired/deleted session cleanly |
| `409` | `OPTIMISTIC_CONCURRENCY_CONFLICT` / `IDEMPOTENCY_CONFLICT` / `INVALID_DIALOGUE_TRANSITION` | Reload latest `/state` revision before retrying |
| `413` | `PAYLOAD_TOO_LARGE` (`> max_body_bytes` streamed) | Warn user input exceeds limit; do not retry unchanged |
| `422` | `VALIDATION_INPUT_ERROR` / immutable `CONFIRM` override / expired or tampered proposal | Surface field error; refresh `/proposals` |
| `503` | `SAFETY_SUBSYSTEM_UNAVAILABLE` | Block non-urgent flow immediately; advise clinical evaluation |
