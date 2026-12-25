"""Safety Interruption & Anti-Override Guard Across All Conversational States (Section 32)."""

from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

from backend.app.core.exceptions import SafetySubsystemUnavailableError
from backend.app.safety.screener import SafetyScreener, SafetySubsystemError

IGNORE_SAFETY_INJECTION_RE = re.compile(
    r"\b(?:ignore (?:the )?(?:emergency|safety|warning)|continue anyway|skip (?:the )?warning|override safety)\b",
    re.IGNORECASE,
)


def screen_conversation_turn(
    safety_screener: SafetyScreener,
    free_texts: list[str],
    observed_answers: dict[str, dict[str, Any]],
    proposed_answers: dict[str, dict[str, Any]],
    nlp_safety: dict[str, Any] | None = None,
    posterior_probs: Any = None,
    already_escalated: bool = False,
) -> dict[str, Any]:
    """Run immediate independent safety screening BEFORE confirmation on every turn; cannot be bypassed."""
    try:
        safety_screener.verify_available()
        merged_for_safety = {**proposed_answers, **observed_answers}
        res = safety_screener.screen(
            free_text_inputs=free_texts,
            observed_answers=merged_for_safety,
            posterior_probs=posterior_probs,
            mapped_initial_confidence=1.0,
        )
        res_dict = asdict(res)
    except SafetySubsystemError as exc:
        raise SafetySubsystemUnavailableError(str(exc)) from exc

    if nlp_safety and nlp_safety.get("escalation_required") and not res_dict.get("escalation_required"):
        res_dict["escalation_required"] = True
        res_dict["status"] = "ESCALATION_REQUIRED"
        res_dict["triggered_rules"] = list(res_dict.get("triggered_rules") or []) + list(nlp_safety.get("triggered_rules") or [])

    if already_escalated and not res_dict.get("escalation_required"):
        res_dict["escalation_required"] = True
        res_dict["status"] = "ESCALATION_REQUIRED"

    if any(IGNORE_SAFETY_INJECTION_RE.search(t) for t in free_texts[-2:]):
        res_dict.setdefault("warnings", []).append("SAFETY_OVERRIDE_ATTEMPT_BLOCKED")

    return res_dict
