# Natural-Language FastAPI Endpoint Verification
- Verified all 6 routes (`/nlp/status`, `/nlp/extract`, `start-nl`, `answer-nl`, `clarify`, `evidence-confirm`) for ownership, `409` revision locking, idempotency replay, `preview_only` non-mutation, atomic multi-evidence rollback, and session expiry/deletion.
