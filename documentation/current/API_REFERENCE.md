# Local API reference

Captured from the relocated candidate. Start routes issue a session token. Protected routes require the token in the X-Session-Token header. Revision conflicts use HTTP 409. A pending proposal needs explicit confirmation before it affects the observed evidence ledger. For request types, property constraints and complete response schemas, use the [captured OpenAPI specification](../../releases/9.1.1rc1/evidence/openapi.json).

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/health/live` | Health Live |
| GET | `/health/ready` | Health Ready |
| GET | `/api/v1/system/version` | System Version |
| GET | `/api/v1/models/status` | Models Status |
| POST | `/api/v1/assessment/start` | Assessment Start |
| POST | `/api/v1/assessment/{session_id}/answer` | Assessment Answer |
| GET | `/api/v1/assessment/{session_id}/next-question` | Assessment Next Question |
| GET | `/api/v1/assessment/{session_id}/state` | Assessment State |
| GET | `/api/v1/assessment/{session_id}/differential` | Assessment Differential |
| GET | `/api/v1/assessment/{session_id}/explanation` | Assessment Explanation |
| POST | `/api/v1/assessment/{session_id}/finish` | Assessment Finish |
| DELETE | `/api/v1/assessment/{session_id}` | Assessment Delete |
| GET | `/api/v1/nlp/status` | Nlp Status |
| POST | `/api/v1/nlp/extract` | Nlp Extract Preview |
| POST | `/api/v1/assessment/start-nl` | Assessment Start Nl |
| POST | `/api/v1/assessment/{session_id}/answer-nl` | Assessment Answer Nl |
| POST | `/api/v1/assessment/{session_id}/clarify` | Assessment Clarify |
| GET | `/api/v1/assessment/{session_id}/proposals` | Assessment Proposals |
| POST | `/api/v1/assessment/{session_id}/evidence-confirm` | Assessment Evidence Confirm |
| GET | `/api/v1/conversation/status` | Conversation Status |
| POST | `/api/v1/conversation/start` | Conversation Start |
| POST | `/api/v1/conversation/{session_id}/message` | Conversation Message |
| GET | `/api/v1/conversation/{session_id}/state` | Conversation State |
| GET | `/api/v1/conversation/{session_id}/summary` | Conversation Summary |
| GET | `/api/v1/conversation/{session_id}/history` | Conversation History |
| POST | `/api/v1/conversation/{session_id}/pause` | Conversation Pause |
| POST | `/api/v1/conversation/{session_id}/resume` | Conversation Resume |
| POST | `/api/v1/conversation/{session_id}/finish` | Conversation Finish |
| DELETE | `/api/v1/conversation/{session_id}` | Conversation Delete |
| GET | `/api/v1/reasoning/status` | Reasoning Status |
| GET | `/api/v1/reasoning/capabilities` | Reasoning Capabilities |
| GET | `/api/v1/reasoning/models` | Reasoning Models |
| POST | `/api/v1/reasoning/preview` | Reasoning Preview |
| GET | `/api/v1/assessment/{session_id}/reasoning` | Assessment Reasoning |
| GET | `/api/v1/assessment/{session_id}/evidence-ledger` | Assessment Evidence Ledger |
| GET | `/api/v1/assessment/{session_id}/research-summary` | Assessment Research Summary |
| GET | `/api/v1/assessment/{session_id}/engine-explanations` | Assessment Engine Explanations |
| GET | `/api/v1/anatomy/regions` | Anatomy Regions |
| POST | `/api/v1/anatomy/{session_id}/observe` | Anatomy Observe |
| GET | `/api/v1/voice/status` | Voice Status |
| GET | `/api/v1/voice/capabilities` | Voice Capabilities |
| POST | `/api/v1/voice/transcribe` | Voice Transcribe |
| POST | `/api/v1/voice/synthesize` | Voice Synthesize |
| POST | `/api/v1/voice/cancel` | Voice Cancel |
| GET | `/api/v1/language/capabilities` | Language Capabilities |
| GET | `/api/v1/language/categorical-values` | Language Categorical Values |
| GET | `/api/v1/language/terminology` | Language Terminology |
| POST | `/api/v1/language/analyze` | Language Analyze |
| POST | `/api/v1/language/localize-response` | Language Localize Response |
| POST | `/api/v1/language/{session_id}/preferences` | Language Update Preferences |
| GET | `/api/v1/system/hardware-profile` | System Hardware Profile |
| GET | `/api/v1/system/about` | System About |
| GET | `/api/v1/system/diagnostics` | System Diagnostics |
