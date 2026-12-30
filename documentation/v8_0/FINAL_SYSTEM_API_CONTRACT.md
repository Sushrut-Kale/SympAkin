# Final System API Contract (V8.0)

Key routes:
- `GET /health/ready`
- `POST /api/v1/assessment/start`, `GET .../state`, `POST .../answer`, `GET .../differential`, `GET .../next-question`, `DELETE .../{sid}`
- `POST /api/v1/anatomy/{sid}/observe`, `GET /api/v1/anatomy/regions`
- `GET /api/v1/voice/status`, `GET /api/v1/voice/capabilities`, `POST /api/v1/voice/transcribe`, `POST /api/v1/voice/synthesize`, `POST /api/v1/voice/cancel`
- `GET /api/v1/language/capabilities`, `GET /api/v1/language/terminology`, **`GET /api/v1/language/categorical-values`**, `POST /api/v1/language/analyze`, `POST /api/v1/language/localize-response` (404 on unknown keys), `POST /api/v1/language/{sid}/preferences`
