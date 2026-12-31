"""Deterministic Multi-Intent Execution Plan Router (Section 14)."""

from __future__ import annotations

from dataclasses import dataclass, field

from nlp.conversation.schemas import IntentRecognitionResult, PatientIntent

META_INTERRUPTION_INTENTS = frozenset({
    PatientIntent.ASK_QUESTION_MEANING,
    PatientIntent.REQUEST_REPEAT,
    PatientIntent.REQUEST_SUMMARY,
    PatientIntent.REQUEST_EXPLANATION,
})


@dataclass
class RoutedExecutionPlan:
    steps: list[str] = field(default_factory=list)
    has_safety_priority: bool = False
    is_terminal_control: bool = False
    has_conflict: bool = False
    conflict_prompt: str | None = None
    preserves_pending_question: bool = False


def route_intents(intent_res: IntentRecognitionResult, has_active_question: bool) -> RoutedExecutionPlan:
    """Order multi-intent actions deterministically without losing clinical context."""
    intents = set(intent_res.priority_ordered_intents)
    steps: list[str] = []

    if intent_res.ambiguous_conflict:
        return RoutedExecutionPlan(
            steps=["ASK_CONFLICT_CLARIFICATION"],
            has_conflict=True,
            conflict_prompt=intent_res.conflict_prompt,
            preserves_pending_question=has_active_question,
        )

    if PatientIntent.REPORT_NEW_URGENT_SYMPTOM in intents:
        steps.append("EMERGENCY_SAFETY_ESCALATION")
        return RoutedExecutionPlan(steps=steps, has_safety_priority=True)

    if PatientIntent.REQUEST_STOP in intents:
        return RoutedExecutionPlan(steps=["TERMINATE_SESSION"], is_terminal_control=True)
    if PatientIntent.REQUEST_PAUSE in intents:
        return RoutedExecutionPlan(steps=["PAUSE_SESSION"], is_terminal_control=True)
    if PatientIntent.REQUEST_RESUME in intents:
        steps.append("RESUME_SESSION")

    if PatientIntent.CORRECT_OBSERVATION in intents:
        steps.append("PROCESS_CORRECTION")
    if PatientIntent.CONFIRM_ALL in intents or PatientIntent.CONFIRM_PROPOSAL in intents or PatientIntent.REJECT_PROPOSAL in intents:
        steps.append("PROCESS_PROPOSAL_DECISION")
    if PatientIntent.CLARIFY_OBSERVATION in intents:
        steps.append("PROCESS_CLARIFICATION")
    if PatientIntent.SKIP_QUESTION in intents:
        steps.append("SKIP_ACTIVE_QUESTION")
    elif intents & {
        PatientIntent.ANSWER_YES,
        PatientIntent.ANSWER_NO,
        PatientIntent.ANSWER_UNCERTAIN,
        PatientIntent.ANSWER_CATEGORICAL,
        PatientIntent.ANSWER_MULTI_SELECT,
        PatientIntent.ANSWER_DURATION,
        PatientIntent.ANSWER_SEVERITY,
        PatientIntent.ANSWER_FREQUENCY,
        PatientIntent.ANSWER_LOCATION,
        PatientIntent.ANSWER_NUMERIC,
    }:
        steps.append("INTERPRET_CONTEXTUAL_ANSWER")

    if PatientIntent.INITIAL_COMPLAINT in intents or PatientIntent.ADD_SYMPTOM in intents:
        steps.append("EXTRACT_AND_PROPOSE_OBSERVATIONS")

    if intents & META_INTERRUPTION_INTENTS:
        steps.append("HANDLE_PATIENT_INTERRUPTION")
    if PatientIntent.GREETING in intents and len(steps) == 0:
        steps.append("RESPOND_GREETING")
    if PatientIntent.OUT_OF_SCOPE in intents and len(steps) == 0:
        steps.append("RESPOND_OUT_OF_SCOPE")
    if PatientIntent.UNRECOGNIZED in intents and len(steps) == 0:
        steps.append("RESPOND_ABSTAIN_CLARIFY")

    return RoutedExecutionPlan(
        steps=steps,
        preserves_pending_question=has_active_question and bool(intents & META_INTERRUPTION_INTENTS),
    )
