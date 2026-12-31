"""Deterministic V4.1 Dialogue Policy Enforcing Safety > Confirmation > Clarification > Contradiction > Questioning (Section 24)."""

from __future__ import annotations

from typing import Any

from nlp.conversation.schemas import DialogueState


def decide_next_dialogue_state(
    safety_escalated: bool,
    pending_proposals: list[dict[str, Any]],
    active_clarification: dict[str, Any] | None,
    contradictions: list[dict[str, Any]],
    pending_question: dict[str, Any] | None,
    assessment_state_str: str,
    has_confirmed_any: bool,
    turn_number: int,
) -> DialogueState:
    """Choose next explicit DialogueState according to strict safety & confirmation-first policy priority."""
    if safety_escalated or assessment_state_str == "ESCALATION_REQUIRED":
        return DialogueState.ESCALATION_REQUIRED
    if contradictions:
        return DialogueState.RESOLVING_CONTRADICTION
    if active_clarification is not None:
        return DialogueState.AWAITING_CLARIFICATION
    # Priority 2: Required confirmation blocks next diagnostic EIG question until proposals resolved!
    if pending_proposals:
        return DialogueState.AWAITING_EVIDENCE_CONFIRMATION
    if assessment_state_str == "ASSESSMENT_COMPLETE":
        return DialogueState.ASSESSMENT_COMPLETE
    if assessment_state_str in ("INSUFFICIENT_EVIDENCE", "UNSUPPORTED_PRESENTATION"):
        return DialogueState.INSUFFICIENT_INFORMATION
    if pending_question is not None:
        # On turn 0 with no chief complaint yet, await initial complaint before presenting raw EIG priors
        if turn_number == 0 and not has_confirmed_any:
            return DialogueState.AWAITING_INITIAL_COMPLAINT
        return DialogueState.AWAITING_MEDICAL_ANSWER
    if not has_confirmed_any:
        return DialogueState.AWAITING_INITIAL_COMPLAINT
    return DialogueState.ASSESSMENT_COMPLETE
