"""Explicit Auditable Dialogue State Machine (Section 9)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from nlp.conversation.exceptions import IllegalDialogueTransitionError
from nlp.conversation.schemas import TERMINAL_DIALOGUE_STATES, DialogueState

LEGAL_DIALOGUE_TRANSITIONS: dict[DialogueState, frozenset[DialogueState]] = {
    DialogueState.SESSION_INITIALIZED: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.EXTRACTING_OBSERVATIONS,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.AWAITING_INITIAL_COMPLAINT: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.EXTRACTING_OBSERVATIONS,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ASSESSMENT_PAUSED,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_EXPIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.EXTRACTING_OBSERVATIONS: frozenset({
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.PROCESSING_CORRECTION,
        DialogueState.RESOLVING_CONTRADICTION,
        DialogueState.UPDATING_CONFIRMED_EVIDENCE,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.ASSESSMENT_COMPLETE,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ESCALATION_REQUIRED,
    }),
    DialogueState.AWAITING_EVIDENCE_CONFIRMATION: frozenset({
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.EXTRACTING_OBSERVATIONS,
        DialogueState.UPDATING_CONFIRMED_EVIDENCE,
        DialogueState.PROCESSING_CORRECTION,
        DialogueState.RESOLVING_CONTRADICTION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.ASSESSMENT_PAUSED,
        DialogueState.ASSESSMENT_COMPLETE,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_EXPIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.AWAITING_CLARIFICATION: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.EXTRACTING_OBSERVATIONS,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.UPDATING_CONFIRMED_EVIDENCE,
        DialogueState.PROCESSING_CORRECTION,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.ASSESSMENT_PAUSED,
        DialogueState.ASSESSMENT_COMPLETE,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_EXPIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.AWAITING_MEDICAL_ANSWER: frozenset({
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.EXTRACTING_OBSERVATIONS,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.PROCESSING_CORRECTION,
        DialogueState.RESOLVING_CONTRADICTION,
        DialogueState.UPDATING_CONFIRMED_EVIDENCE,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.ASSESSMENT_PAUSED,
        DialogueState.ASSESSMENT_COMPLETE,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_EXPIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.PROCESSING_CORRECTION: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.UPDATING_CONFIRMED_EVIDENCE,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.ASSESSMENT_PAUSED,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.RESOLVING_CONTRADICTION: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.UPDATING_CONFIRMED_EVIDENCE,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.ASSESSMENT_PAUSED,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.UPDATING_CONFIRMED_EVIDENCE: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.SELECTING_NEXT_QUESTION,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.ASSESSMENT_COMPLETE,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ESCALATION_REQUIRED,
    }),
    DialogueState.SELECTING_NEXT_QUESTION: frozenset({
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.ASSESSMENT_COMPLETE,
        DialogueState.INSUFFICIENT_INFORMATION,
        DialogueState.ESCALATION_REQUIRED,
    }),
    DialogueState.ASSESSMENT_PAUSED: frozenset({
        DialogueState.AWAITING_INITIAL_COMPLAINT,
        DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
        DialogueState.AWAITING_CLARIFICATION,
        DialogueState.RESOLVING_CONTRADICTION,
        DialogueState.PROCESSING_CORRECTION,
        DialogueState.AWAITING_MEDICAL_ANSWER,
        DialogueState.ESCALATION_REQUIRED,
        DialogueState.SESSION_EXPIRED,
        DialogueState.SESSION_TERMINATED,
    }),
    DialogueState.ASSESSMENT_COMPLETE: frozenset(),
    DialogueState.INSUFFICIENT_INFORMATION: frozenset(),
    DialogueState.ESCALATION_REQUIRED: frozenset(),
    DialogueState.SESSION_EXPIRED: frozenset(),
    DialogueState.SESSION_TERMINATED: frozenset(),
}


class DialogueStateMachine:
    """Enforces valid state transitions and records auditable state history."""

    @staticmethod
    def is_terminal(state: DialogueState) -> bool:
        return state in TERMINAL_DIALOGUE_STATES

    @staticmethod
    def validate_transition(cur_state: DialogueState, target_state: DialogueState) -> None:
        if cur_state in TERMINAL_DIALOGUE_STATES:
            raise IllegalDialogueTransitionError(cur_state.value, target_state.value, "Terminal dialogue state is immutable")
        allowed = LEGAL_DIALOGUE_TRANSITIONS.get(cur_state, frozenset())
        if target_state not in allowed:
            raise IllegalDialogueTransitionError(cur_state.value, target_state.value)

    @staticmethod
    def apply_transition(
        conv_meta: dict[str, Any],
        target_state: DialogueState,
        trigger: str,
        turn_id: int,
    ) -> DialogueState:
        cur_state = DialogueState(conv_meta["dialogue_state"])
        if cur_state == target_state and target_state in (
            DialogueState.AWAITING_INITIAL_COMPLAINT,
            DialogueState.AWAITING_EVIDENCE_CONFIRMATION,
            DialogueState.AWAITING_CLARIFICATION,
            DialogueState.AWAITING_MEDICAL_ANSWER,
        ):
            pass
        else:
            DialogueStateMachine.validate_transition(cur_state, target_state)
        conv_meta.setdefault("state_history", []).append({
            "from_state": cur_state.value,
            "to_state": target_state.value,
            "trigger": trigger,
            "turn_id": turn_id,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        conv_meta["dialogue_state"] = target_state.value
        return target_state
