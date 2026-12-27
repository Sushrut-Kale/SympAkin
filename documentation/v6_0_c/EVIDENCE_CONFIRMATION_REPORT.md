# Confirmation-First Evidence Integrity Report

- All extracted NLP symptom entities and 3D anatomy selections enter `pending_proposals` with `requires_confirmation=true` and `CONFIRMED=0` until explicit user action (`13_pending_observations.png`).
- `sanitizeProposalActions` in `frontend/src/services/api/client.ts` strips extra mutation fields (`presence_status`, `evidence_id`, `value`) from `CONFIRM` payloads; verified in Vitest (`apiClientAndSecurity.test.ts` & `evidenceConfirmationUi.test.tsx`) and Playwright (`SCEN_11`..`SCEN_13`).
