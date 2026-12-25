# Final Frontend API Contract (V5.0-E-R Remediated)

- **OpenAPI Source:** `artifacts/evaluation_v5_0_e_r/manifests/openapi_schema_v5er.json` (`37` paths, `29` Pydantic components)
- **Research-Use Presentation Restrictions:** Frontend MUST display Confirmed, Pending, Unsupported, Uncertain, Association Relevance (`ASSOCIATION_RELEVANCE_SCORE` != disease probability), Safety Escalation, and Research-Use-Only Notice (`NOT a clinical diagnosis or doctor replacement`).

## Discriminated Confirmation Contract Examples
- **Immutable Confirm (`action="CONFIRM"`):**
```json
{"items": [{"proposal_id": "prop_r1_E_91_1_abc123", "action": "CONFIRM"}], "expected_revision": 1, "idempotency_key": "ui_req_01"}
```
*(Sending `presence_status`, `value`, `evidence_id`, or any extra field under `CONFIRM` returns HTTP `422`.)*
- **Two-Step Correction (`action="CORRECT"`):**
```json
{"items": [{"proposal_id": "prop_r1_E_91_1_abc123", "action": "CORRECT", "presence_status": "ABSENT"}], "expected_revision": 1}
```
Returns `staged_correction_proposals` requiring subsequent `CONFIRM`.

| Endpoint Path | Methods | Summary |
|---|---|---|
| `/api/v1/assessment/start` | `POST` | Assessment Start |
| `/api/v1/assessment/start-nl` | `POST` | Assessment Start Nl |
| `/api/v1/assessment/{session_id}` | `DELETE` | Assessment Delete |
| `/api/v1/assessment/{session_id}/answer` | `POST` | Assessment Answer |
| `/api/v1/assessment/{session_id}/answer-nl` | `POST` | Assessment Answer Nl |
| `/api/v1/assessment/{session_id}/clarify` | `POST` | Assessment Clarify |
| `/api/v1/assessment/{session_id}/differential` | `GET` | Assessment Differential |
| `/api/v1/assessment/{session_id}/engine-explanations` | `GET` | Assessment Engine Explanations |
| `/api/v1/assessment/{session_id}/evidence-confirm` | `POST` | Assessment Evidence Confirm |
| `/api/v1/assessment/{session_id}/evidence-ledger` | `GET` | Assessment Evidence Ledger |
| `/api/v1/assessment/{session_id}/explanation` | `GET` | Assessment Explanation |
| `/api/v1/assessment/{session_id}/finish` | `POST` | Assessment Finish |
| `/api/v1/assessment/{session_id}/next-question` | `GET` | Assessment Next Question |
| `/api/v1/assessment/{session_id}/proposals` | `GET` | Assessment Proposals |
| `/api/v1/assessment/{session_id}/reasoning` | `GET` | Assessment Reasoning |
| `/api/v1/assessment/{session_id}/research-summary` | `GET` | Assessment Research Summary |
| `/api/v1/assessment/{session_id}/state` | `GET` | Assessment State |
| `/api/v1/conversation/start` | `POST` | Conversation Start |
| `/api/v1/conversation/status` | `GET` | Conversation Status |
| `/api/v1/conversation/{session_id}` | `DELETE` | Conversation Delete |
| `/api/v1/conversation/{session_id}/finish` | `POST` | Conversation Finish |
| `/api/v1/conversation/{session_id}/history` | `GET` | Conversation History |
| `/api/v1/conversation/{session_id}/message` | `POST` | Conversation Message |
| `/api/v1/conversation/{session_id}/pause` | `POST` | Conversation Pause |
| `/api/v1/conversation/{session_id}/resume` | `POST` | Conversation Resume |
| `/api/v1/conversation/{session_id}/state` | `GET` | Conversation State |
| `/api/v1/conversation/{session_id}/summary` | `GET` | Conversation Summary |
| `/api/v1/models/status` | `GET` | Models Status |
| `/api/v1/nlp/extract` | `POST` | Nlp Extract Preview |
| `/api/v1/nlp/status` | `GET` | Nlp Status |
| `/api/v1/reasoning/capabilities` | `GET` | Reasoning Capabilities |
| `/api/v1/reasoning/models` | `GET` | Reasoning Models |
| `/api/v1/reasoning/preview` | `POST` | Reasoning Preview |
| `/api/v1/reasoning/status` | `GET` | Reasoning Status |
| `/api/v1/system/version` | `GET` | System Version |
| `/health/live` | `GET` | Health Live |
| `/health/ready` | `GET` | Health Ready |
