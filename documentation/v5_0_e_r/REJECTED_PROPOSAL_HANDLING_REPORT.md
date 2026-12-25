# Rejected Initial Proposal Recovery Report

- Rejecting all initial proposals marks proposals `REJECTED` with zero commits (`rejected_influenced_reasoning=0`), increments `rejected_initial_batches`, and enters `AWAITING_CLARIFICATION` with `REJECTED_INITIAL_PROPOSAL_RECOVERY` structured choices (or abstains cleanly to `INSUFFICIENT_INFORMATION` once `max_clarification_attempts=2` is reached).
