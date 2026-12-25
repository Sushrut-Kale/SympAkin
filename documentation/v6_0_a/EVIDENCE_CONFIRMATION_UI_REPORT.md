# Confirmation-First UI Architecture

`PendingProposalsPanel.tsx` displays span text, canonical `evidence_id`, proposed polarity, and link confidence. `sanitizeProposalActions()` strips any extra field from `CONFIRM` payloads (`{ proposal_id, action: 'CONFIRM' }` strictly).
