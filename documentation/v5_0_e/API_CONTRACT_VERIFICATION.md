# API Contract Verification

- **Exported Live OpenAPI Schema:** `artifacts/evaluation_v5_0_e/manifests/openapi_schema.json`
- **Total FastAPI Routes:** `37` (`25` schema components)
- **8 Versioned Reasoning Endpoints Verified:** `/api/v1/assessment/{session_id}/engine-explanations, /api/v1/assessment/{session_id}/evidence-ledger, /api/v1/assessment/{session_id}/reasoning, /api/v1/assessment/{session_id}/research-summary, /api/v1/reasoning/capabilities, /api/v1/reasoning/models, /api/v1/reasoning/preview, /api/v1/reasoning/status`
- **Validation Error Enforcement:** Malformed JSON `=422`, Oversized payload `=413`, Mode injection `=422`, License injection `=422`.
