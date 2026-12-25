# Immutable Evidence Confirmation Architecture (`DEF_01` Remediation)

- **Discriminated Schemas:** `backend/app/schemas/assessment.py` (`ConfirmProposalItem`, `RejectProposalItem`, `CorrectProposalItem` with `Field(discriminator='action')`, `extra='forbid'`) and matching `nlp/conversation/schemas.py` (`ProposalSelectionAction`).
- **Forbid Immutable Overrides Under `CONFIRM`:** Even identical `presence_status`, `evidence_id`, `value`, `is_correction`, or unexpected fields (`severity`, `duration`, `anatomy`, `laterality`, `experiencer`, `temporality`, `proposal_digest`, etc.) are rejected at both Pydantic schema layer AND `AssessmentService.confirm_evidence_batch` / `ConversationEngine.process_message` (`55` attack checks -> `0` unauthorized mutations).
- **Clarification Isolation:** `clarify_observation` binds allowed concepts to `target_clar['candidate_concepts']` and stages newly resolved symptoms strictly as `AWAITING_CONFIRMATION` proposals instead of directly bypassing Policy C.
