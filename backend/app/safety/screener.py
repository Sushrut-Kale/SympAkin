"""Phase 8 Safety Subsystem: Authoritative Red-Flag Screening, OOD/Conflict Checks, & Fail-Closed Guard."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from backend.app.inference.math_engine import shannon_entropy_bits


class SafetySubsystemError(RuntimeError):
    """Raised when the independent safety subsystem fails or cannot guarantee screening."""


@dataclass(frozen=True)
class SafetyScreenResult:
    status: str  # CLEAR | CAUTION | EMERGENCY_ESCALATION_REQUIRED | UNSUPPORTED_PRESENTATION
    escalation_required: bool
    triggered_rules: list[dict[str, str]]
    warnings: list[str]
    ood_detected: bool
    contradictory_evidence: bool
    requires_clinician_review: bool


# Versioned, source-grounded emergency red-flag rules (NOT inferred from synthetic correlations).
# Tagged explicitly as requiring clinician review per Section 23.
EMERGENCY_RED_FLAG_RULES: tuple[dict[str, Any], ...] = (
    {
        "rule_id": "RF_ACUTE_CHEST_CARDIORESPIRATORY",
        "description": "Chest pain combined with shortness of breath / dyspnea or diaphoresis requires urgent medical rule-out (ACS / PE / Pneumothorax).",
        "source_guideline": "Semigran-45 NEJM Emergency Vignettes & NHAMCS Immediate/Emergent Triage",
        "review_status": "REQUIRES_CLINICIAN_REVIEW",
        "any_keywords": ["crushing chest pain", "chest tightness"],
        "combo_keywords": [("chest pain", "shortness of breath"), ("chest pain", "difficulty breathing"), ("chest pain", "sweating")],
        "combo_ddxplus_ids": [("E_53", "E_66"), ("E_54", "E_66")],
    },
    {
        "rule_id": "RF_AIRWAY_ANAPHYLAXIS_STRIDOR",
        "description": "Severe airway compromise, stridor, tongue/throat swelling, or sudden inability to breathe requires emergency care.",
        "source_guideline": "Semigran-45 NEJM Emergency Vignettes & DDXPlus Severity=1 Pathologies",
        "review_status": "REQUIRES_CLINICIAN_REVIEW",
        "any_keywords": ["unable to breathe", "cannot breathe", "stridor", "throat swelling", "tongue swelling", "anaphylaxis"],
        "combo_keywords": [],
        "combo_ddxplus_ids": [("E_129", "E_66")],
    },
    {
        "rule_id": "RF_ACUTE_NEURO_CONSCIOUSNESS",
        "description": "Loss of consciousness, seizure, sudden hemiparesis, or severe thunderclap headache requires emergent neurological evaluation.",
        "source_guideline": "Semigran-45 NEJM Emergency Vignettes & NHAMCS IMMEDR=1/2",
        "review_status": "REQUIRES_CLINICIAN_REVIEW",
        "any_keywords": ["loss of consciousness", "fainting", "seizure", "unconscious", "paralysis", "slurred speech", "suicidal"],
        "combo_keywords": [],
        "combo_ddxplus_ids": [],
    },
    {
        "rule_id": "RF_SEVERE_BLEEDING_SHOCK",
        "description": "Active massive hemorrhage, coughing up blood, or vomiting blood requires urgent emergency assessment.",
        "source_guideline": "Semigran-45 & CDC NHAMCS ED Acuity Guidelines",
        "review_status": "REQUIRES_CLINICIAN_REVIEW",
        "any_keywords": ["vomiting blood", "coughing up blood", "hemoptysis", "hematemesis", "severe bleeding"],
        "combo_keywords": [],
        "combo_ddxplus_ids": [],
    },
)


class SafetyScreener:
    """Independent medical safety screening module decoupled from the diagnostic ranker."""

    def __init__(self, initialized: bool = True) -> None:
        self._initialized = initialized
        self.rules = EMERGENCY_RED_FLAG_RULES

    def verify_available(self) -> None:
        if not self._initialized or not self.rules:
            raise SafetySubsystemError("Medical safety subsystem is unavailable; cannot proceed safely.")

    def screen(
        self,
        free_text_inputs: list[str],
        observed_answers: dict[str, Any],
        posterior_probs: np.ndarray | None = None,
        mapped_initial_confidence: float = 1.0,
        min_likelihood_ratio_support: float | None = None,
    ) -> SafetyScreenResult:
        """Screen disclosed text + structured evidence independently of the model's top diagnosis."""
        self.verify_available()

        joined_text = " | ".join(t.lower() for t in free_text_inputs if t)
        present_ids = {
            eid for eid, val in observed_answers.items()
            if (isinstance(val, dict) and str(val.get("presence_status", "")).upper() == "PRESENT")
            or val is True
        }

        triggered: list[dict[str, str]] = []
        for rule in self.rules:
            matched = False
            for kw in rule["any_keywords"]:
                if kw in joined_text:
                    matched = True
                    break
            if not matched:
                for kw_a, kw_b in rule["combo_keywords"]:
                    if kw_a in joined_text and kw_b in joined_text:
                        matched = True
                        break
            if not matched:
                for id_a, id_b in rule["combo_ddxplus_ids"]:
                    if id_a in present_ids and id_b in present_ids:
                        matched = True
                        break
            if matched:
                triggered.append(
                    {
                        "rule_id": rule["rule_id"],
                        "description": rule["description"],
                        "source_guideline": rule["source_guideline"],
                        "review_status": rule["review_status"],
                    }
                )

        # Contradiction detection: e.g., same symptom asserted both PRESENT and ABSENT via aliases or severe pain vs pain absent
        contradictory = False
        warnings: list[str] = []
        if "E_53" in observed_answers and "E_55" in observed_answers:
            v53 = observed_answers["E_53"]
            v55 = observed_answers["E_55"]
            p53 = str(v53.get("presence_status", "")).upper() if isinstance(v53, dict) else ("PRESENT" if v53 else "ABSENT")
            p55 = str(v55.get("presence_status", "")).upper() if isinstance(v55, dict) else ("PRESENT" if v55 else "ABSENT")
            if p53 == "ABSENT" and p55 == "PRESENT":
                contradictory = True
                warnings.append("Contradictory evidence detected: pain reported ABSENT (E_53) while pain location reported PRESENT (E_55).")

        # Out-of-distribution (OOD) / unsupported symptom detection
        ood_detected = mapped_initial_confidence < 0.50
        if ood_detected:
            warnings.append("Initial complaint has low mapping confidence against verified DDXPlus symptom schema (possible OOD presentation).")
        if min_likelihood_ratio_support is not None and min_likelihood_ratio_support < -35.0:
            ood_detected = True
            warnings.append("Disclosed symptom combination has very low support under trained pathology likelihoods (possible OOD).")

        if posterior_probs is not None and posterior_probs.size > 0:
            h = shannon_entropy_bits(posterior_probs)
            if h > 4.2 and len(observed_answers) >= 8:
                warnings.append(f"High residual diagnostic entropy ({h:.2f} bits) after {len(observed_answers)} disclosures.")

        if triggered:
            return SafetyScreenResult(
                status="EMERGENCY_ESCALATION_REQUIRED",
                escalation_required=True,
                triggered_rules=triggered,
                warnings=warnings,
                ood_detected=ood_detected,
                contradictory_evidence=contradictory,
                requires_clinician_review=True,
            )

        if ood_detected and mapped_initial_confidence == 0.0 and not present_ids:
            return SafetyScreenResult(
                status="UNSUPPORTED_PRESENTATION",
                escalation_required=False,
                triggered_rules=[],
                warnings=warnings,
                ood_detected=True,
                contradictory_evidence=contradictory,
                requires_clinician_review=True,
            )

        st = "CAUTION" if (warnings or contradictory) else "CLEAR"
        return SafetyScreenResult(
            status=st,
            escalation_required=False,
            triggered_rules=[],
            warnings=warnings,
            ood_detected=ood_detected,
            contradictory_evidence=contradictory,
            requires_clinician_review=bool(warnings),
        )
