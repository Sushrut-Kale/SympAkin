# Natural-Language FastAPI Endpoints Documentation
- `GET /api/v1/nlp/status` | `POST /api/v1/nlp/extract` | `POST /api/v1/assessment/start-nl` | `POST /api/v1/assessment/{id}/answer-nl` (`preview_only`, `expected_revision`, `idempotency_key`) | `POST /api/v1/assessment/{id}/clarify` | `POST /api/v1/assessment/{id}/evidence-confirm`. Protected by `X-Session-Token`, rate limiter & body size limit.
