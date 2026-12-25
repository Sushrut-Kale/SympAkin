# Final Frontend API Contract (From Verified OpenAPI Schema)

> Authoritative machine-readable schema: `artifacts/evaluation_v5_0_e/manifests/openapi_schema.json` (`37` endpoints, `25` Pydantic components).

## Mandatory Frontend Rules
1. Never auto-commit NLP proposals; render `pending_proposals` and invoke `/api/v1/assessment/{session_id}/evidence-confirm` with explicit `action="CONFIRM" | "CORRECT" | "REJECT"`. (Once `DEF_01` is fixed, `CONFIRM` must omit polarity mutations and `CORRECT` must be used when the user alters polarity/value).
2. Always track monotonic `revision` (expect HTTP `409` on concurrent stale updates) and send `X-Session-Token`.
3. Render `ScoreType` badges strictly separated (`CLOSED_SET_MODEL_PROBABILITY`, `SOURCE_SPECIFIC_CLASS_PROBABILITY`, `CONDITIONAL_PHENOTYPE_FREQUENCY`, `ASSOCIATION_RELEVANCE_SCORE`, `GRAPH_RELATIONSHIP_SUPPORT`) — NEVER merge or average across engines.
4. Halt non-urgent interview UI whenever `safety_screen.escalation_required == True`.

| Path | Methods | Summary |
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
