# Mandatory Confirmation-First Architecture (`Policy C`)
- `StartNLAssessmentRequest` & `SubmitNLAnswerRequest` default `confirmation_mode="confirm_first"` (`POLICY_C_CONFIRMATION_FIRST`).
- Extracted evidence stages into `pending_proposals` (`AWAITING_CONFIRMATION`, TTL 900s, revision-stamped) with full metadata (`proposal_id`, `canonical_concept_id`, `evidence_id`, `original_span`, `proposed_assertion`, `clinical_attributes`, `confidence`, `provenance`, `expires_at`).
- `/evidence-confirm` supports `PROCESS_ITEMS` (`CONFIRM`/`REJECT`/`CORRECT`), `CONFIRM_ALL`, and `REJECT_ALL` in single SQLite WAL `BEGIN IMMEDIATE` atomic transactions; `GET /proposals` exposes full lifecycle & `proposal_audit_log`.
