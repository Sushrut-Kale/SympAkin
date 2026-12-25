"""Stage 15: Structured Stopping, Uncertainty & Abstention Coordination (Section 36)."""

from __future__ import annotations

from typing import Any

from backend.app.reasoning.schemas import EngineExecutionOutput, ResearchMode


def determine_stopping_and_abstention(
    research_mode: ResearchMode,
    safety_screen: dict[str, Any],
    engine_outputs: dict[str, EngineExecutionOutput],
    next_question_available: bool,
    questions_asked: int,
    max_questions: int,
    user_requested_finish: bool = False,
) -> dict[str, Any]:
    """Explicitly classify stopping vs abstention without equating high association score with clinical certainty."""
    if safety_screen.get("escalation_required"):
        return {"should_stop": True, "abstained": False, "stopping_reason": "SAFETY_INTERRUPTION"}
    if user_requested_finish:
        return {"should_stop": True, "abstained": False, "stopping_reason": "USER_REQUESTED_FINISH"}
    if questions_asked >= max_questions:
        return {"should_stop": True, "abstained": False, "stopping_reason": "QUESTION_BUDGET_EXHAUSTED"}

    executed = [o for o in engine_outputs.values() if o.execution_status == "EXECUTED"]
    abstained_engs = [o for o in engine_outputs.values() if o.abstained]

    if not executed and abstained_engs:
        return {
            "should_stop": not next_question_available,
            "abstained": True,
            "stopping_reason": abstained_engs[0].abstention_reason or "UNSUPPORTED_OR_INSUFFICIENT_EVIDENCE",
        }
    if not next_question_available:
        return {"should_stop": True, "abstained": len(executed) == 0, "stopping_reason": "NO_ELIGIBLE_QUESTIONS_REMAINING"}

    # Preserve legacy stopping behavior strictly in LEGACY_BAYESIAN
    if research_mode == ResearchMode.LEGACY_BAYESIAN:
        v3 = engine_outputs.get("ddxplus_bayesian_eig_v3")
        if v3 and v3.uncertainty.get("max_probability", 0.0) >= 0.90 and questions_asked >= 2:
            return {"should_stop": True, "abstained": False, "stopping_reason": "POSTERIOR_CONFIDENCE_THRESHOLD_REACHED"}

    return {"should_stop": False, "abstained": False, "stopping_reason": None}
