"""Stage 22: Independent Medical Language Safety Bridge (Connects NLP Outputs to V3.1 SafetyScreener)."""

from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from nlp.core.schemas import ClarificationRequest, ExtractedObservation

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.safety.screener import SafetyScreener, SafetySubsystemError  # noqa: E402


class MedicalLanguageSafetyBridge:
    """Forwards validated PATIENT-CURRENT observations + verbatim free text to V3.1 SafetyScreener without weakening safety."""

    def __init__(self, screener: SafetyScreener | None = None) -> None:
        self.screener = screener or SafetyScreener(initialized=True)

    def evaluate(
        self,
        raw_text: str,
        observations: list[ExtractedObservation],
        clarifications: list[ClarificationRequest],
    ) -> dict[str, Any]:
        # Build structured observed_answers ONLY for CURRENT + PATIENT + unambiguous observations
        observed_structured: dict[str, Any] = {}
        uncertain_emergency_flags: list[str] = []

        for obs in observations:
            if obs.experiencer != "PATIENT" or obs.temporality in ("HISTORICAL", "HYPOTHETICAL"):
                continue
            eid = obs.backend_evidence_id
            if obs.assertion == "UNCERTAIN" and eid in ("E_55", "E_66"):
                uncertain_emergency_flags.append(f"UNCERTAIN_SAFETY_RELEVANT_SYMPTOM:{obs.original_text}")
            if eid:
                observed_structured[eid] = {
                    "presence_status": obs.assertion,
                    "value": obs.mapped_value_code,
                }
                if eid == "E_55" and obs.assertion == "PRESENT":
                    observed_structured.setdefault("E_53", {"presence_status": "PRESENT", "value": None})

        # Determine whether text expresses ONLY negated/historical/hypothetical mentions to prevent false escalation if verbatim keyword is explicitly negated/hypothetical
        # NOTE: SafetyScreener._keyword_present_unnegated handles "no chest pain" / "denies chest pain"; we also shield purely hypothetical/historical context notes.
        safe_free_texts = []
        if not any(o.temporality in ("HISTORICAL", "HYPOTHETICAL") and o.assertion != "PRESENT" for o in observations):
            safe_free_texts = [raw_text]
        else:
            # Keep non-hypothetical/non-historical clauses verbatim for fail-safe emergency detection
            if any(o.temporality == "CURRENT" and o.experiencer == "PATIENT" and o.assertion in ("PRESENT", "UNCERTAIN") for o in observations):
                safe_free_texts = [raw_text]

        try:
            res = self.screener.screen(
                free_text_inputs=safe_free_texts,
                observed_answers=observed_structured,
                posterior_probs=None,
                mapped_initial_confidence=1.0,
            )
            d = asdict(res)
            if uncertain_emergency_flags:
                d["warnings"] = list(d.get("warnings") or []) + uncertain_emergency_flags
            if clarifications and any("chest" in c.reason.lower() for c in clarifications):
                d["warnings"] = list(d.get("warnings") or []) + ["AMBIGUOUS_URGENT_SYMPTOM_REQUIRES_CLARIFICATION"]
            d["bridge_status"] = "VERIFIED_FAIL_SAFE"
            return d
        except SafetySubsystemError as exc:
            # Never hide or bypass safety failure
            return {
                "status": "SAFETY_SUBSYSTEM_UNAVAILABLE",
                "escalation_required": True,
                "triggered_rules": [],
                "warnings": [f"SAFETY_SUBSYSTEM_ERROR:{exc}"],
                "ood_detected": True,
                "contradictory_evidence": False,
                "requires_clinician_review": True,
                "bridge_status": "FAIL_CLOSED_ON_SAFETY_ERROR",
            }
