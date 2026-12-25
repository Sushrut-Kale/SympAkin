"""Stage 16: Independent Fail-Closed Safety Screening Preserved Across Engine & Worker Failures (Section 37)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from backend.app.core.exceptions import SafetySubsystemUnavailableError
from backend.app.safety.screener import SafetyScreener, SafetySubsystemError


def run_independent_safety_screen(
    safety_screener: SafetyScreener,
    free_texts: list[str],
    observed_answers: dict[str, dict[str, Any]],
    prior_safety_screen: dict[str, Any] | None = None,
    posterior_probs: Any = None,
    mapped_confidence: float = 1.0,
) -> dict[str, Any]:
    """Always run SafetyScreener unconditionally regardless of engine availability/failure; never clear prior escalation silently."""
    try:
        res = asdict(
            safety_screener.screen(
                free_text_inputs=list(free_texts),
                observed_answers=dict(observed_answers),
                posterior_probs=posterior_probs,
                mapped_initial_confidence=float(mapped_confidence),
            )
        )
    except SafetySubsystemError as exc:
        raise SafetySubsystemUnavailableError(str(exc)) from exc

    # Sticky safety monotonic latch: never silently clear a triggered prior escalation!
    if prior_safety_screen and prior_safety_screen.get("escalation_required") and not res.get("escalation_required"):
        res["escalation_required"] = True
        res["status"] = prior_safety_screen.get("status", "URGENT_ESCALATION")
        res["triggered_rules"] = list(prior_safety_screen.get("triggered_rules", []))
        res["warnings"] = list(dict.fromkeys(list(res.get("warnings", [])) + ["Prior urgent safety escalation retained independently across proposal rejection or update."]))
    elif prior_safety_screen and prior_safety_screen.get("status") == "UNSUPPORTED_PRESENTATION" and not observed_answers:
        res["status"] = "UNSUPPORTED_PRESENTATION"
        res["ood_detected"] = True
    return res
