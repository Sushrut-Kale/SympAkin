"""Clinical Context Decision Policy, Hybrid Dialogue Parsing, Clarification & Confidence Routing (Sections 15-19)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from nlp.attributes.attribute_extractor import attach_clinical_attributes
from nlp.context.context_resolver import resolve_entity_context
from nlp.core.schemas import AnswerParseResult, ClarificationRequest
from nlp.dialogue.answer_parser import parse_structured_answer

SAFETY_RELEVANT_TERMS = frozenset({
    "chest pain", "chest tightness", "shortness of breath", "difficulty breathing",
    "dyspnea", "trouble breathing", "fainting", "syncope", "unconscious",
    "coughing up blood", "hemoptysis", "crushing chest pain", "severe headache",
})

ROUTING_STATES = (
    "ACCEPTED",
    "CLARIFICATION_REQUIRED",
    "ABSTAINED",
    "UNSUPPORTED",
    "CONFLICTING",
    "SAFETY_REVIEW_REQUIRED",
)


@dataclass
class SeparateConfidences:
    entity_detection: float
    entity_type: float
    canonical_linking: float
    assertion: float
    attribute: float
    dialogue: float
    evidence_mapping: float

    def to_dict(self) -> dict[str, float]:
        return {
            "entity_detection": round(self.entity_detection, 4),
            "entity_type": round(self.entity_type, 4),
            "canonical_linking": round(self.canonical_linking, 4),
            "assertion": round(self.assertion, 4),
            "attribute": round(self.attribute, 4),
            "dialogue": round(self.dialogue, 4),
            "evidence_mapping": round(self.evidence_mapping, 4),
        }


def resolve_hybrid_context(
    normalized_text: str,
    start: int,
    end: int,
    entity_text: str,
    shadow_assertion: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Use deterministic V4.0-B rules as PRIMARY; use DistilBERT assertion strictly in shadow disagreement mode."""
    rule_ctx = resolve_entity_context(normalized_text, start, end, entity_text)
    rule_ass = rule_ctx["assertion"]
    rule_conf = float(rule_ctx.get("assertion_confidence", 0.90))

    disagreement = False
    disagreement_detail = None
    safety_review = False
    final_ass = rule_ass

    if shadow_assertion is not None:
        nn_ass = str(shadow_assertion.get("assertion", "PRESENT"))
        nn_conf = float(shadow_assertion.get("confidence", 0.0))
        # Disagreement check on strong neural contradiction vs deterministic rule
        if nn_ass != rule_ass and nn_conf >= 0.72:
            # Never override deterministic rule with weak-label neural; flag disagreement transparently!
            disagreement = True
            disagreement_detail = f"rule={rule_ass} vs shadow_transformer={nn_ass} (conf={nn_conf:.2f})"
            if entity_text.strip().lower() in SAFETY_RELEVANT_TERMS or rule_ass == "UNCERTAIN" or nn_ass == "UNCERTAIN":
                safety_review = True
                if rule_ass in ("PRESENT", "ABSENT") and nn_ass in ("PRESENT", "ABSENT"):
                    # Keep safety-relevant disagreement explicit for confirmation/clarification
                    final_ass = "UNCERTAIN" if not rule_ctx.get("cues") else rule_ass

    return {
        **rule_ctx,
        "assertion": final_ass,
        "rule_assertion": rule_ass,
        "assertion_confidence": rule_conf,
        "shadow_transformer": shadow_assertion,
        "context_disagreement": disagreement,
        "disagreement_detail": disagreement_detail,
        "safety_review_required": safety_review,
        "decision_policy": "RULE_PRIMARY_TRANSFORMER_SHADOW",
    }


def parse_hybrid_answer(
    user_text: str,
    active_question: dict[str, Any] | None = None,
    additional_symptom_count: int = 0,
    nn_answer_pred: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine V4.0-B AnswerParser + active question schema + DistilBERT dialogue classifier cleanly."""
    rule_res: AnswerParseResult = parse_structured_answer(
        user_text,
        active_question=active_question,
        additional_symptom_count=additional_symptom_count,
    )
    diag_conf = 0.90 if rule_res.parsed_type in ("BINARY", "CATEGORICAL", "MULTI_CHOICE", "CORRECTION") else 0.75
    contradiction = False
    clarification_needed = bool(rule_res.is_ambiguous)
    clar_prompt = rule_res.clarification_prompt

    # Only consult transformer when rule result is informational prose or hedged (not explicit categorical/skip/correction)
    if nn_answer_pred is not None and rule_res.parsed_type not in ("SKIPPED", "CORRECTION", "CATEGORICAL", "MULTI_CHOICE", "NUMERICAL"):
        nn_cat = str(nn_answer_pred.get("category", "POSITIVE_OR_INFORMATIVE"))
        nn_c = float(nn_answer_pred.get("confidence", 0.0))
        diag_conf = max(diag_conf, nn_c) if rule_res.presence_status is None else diag_conf

        # Check conflict on direct binary questions (e.g., rule detected PRESENT, nn strongly says NEGATIVE_ANSWER without extra clause)
        has_but_clause = " but " in user_text.lower() or " however " in user_text.lower()
        if rule_res.presence_status == "PRESENT" and nn_cat == "NEGATIVE_ANSWER" and nn_c >= 0.85 and not has_but_clause:
            contradiction = True
            clarification_needed = True
            clar_prompt = "Could you clarify with a simple Yes or No whether you currently have this symptom?"
        elif rule_res.presence_status is None and active_question is not None and nn_c >= 0.80:
            if nn_cat == "NEGATIVE_ANSWER":
                rule_res.presence_status = "ABSENT"
                rule_res.notes = "Resolved to ABSENT via calibrated DistilBERT dialogue answer agreement."
            elif nn_cat == "UNCERTAIN":
                rule_res.presence_status = "UNCERTAIN"
                rule_res.is_ambiguous = True
                clarification_needed = True

    return {
        "rule_parse": rule_res,
        "transformer_prediction": nn_answer_pred,
        "dialogue_confidence": round(float(diag_conf), 4),
        "contradiction_detected": contradiction,
        "clarification_needed": clarification_needed,
        "clarification_prompt": clar_prompt,
    }


def route_observation_decision(
    entity_detection_conf: float,
    linking_conf: float,
    mapping_status: str,
    context_res: dict[str, Any],
    clarification_needed: bool,
    contradictory: bool = False,
    evidence_supported: bool = False,
) -> str:
    """Explicit calibrated routing into ACCEPTED / CLARIFICATION_REQUIRED / ABSTAINED / UNSUPPORTED / CONFLICTING / SAFETY_REVIEW_REQUIRED."""
    if context_res.get("safety_review_required"):
        return "SAFETY_REVIEW_REQUIRED"
    if contradictory:
        return "CONFLICTING"
    if clarification_needed or mapping_status == "CLARIFICATION_REQUIRED":
        return "CLARIFICATION_REQUIRED"
    if entity_detection_conf < 0.45 or linking_conf < 0.35:
        return "ABSTAINED"
    if not evidence_supported or mapping_status in ("UNSUPPORTED", "NOT_APPLICABLE"):
        return "UNSUPPORTED"
    if context_res.get("assertion") in ("UNCERTAIN", "UNKNOWN"):
        return "CLARIFICATION_REQUIRED"
    return "ACCEPTED"


class ClarificationLoopGuard:
    """Tracks unresolved clarifications per session to prevent repeated clarification loops."""

    def __init__(self, max_clarifications_per_turn: int = 2) -> None:
        self.max_per_turn = max_clarifications_per_turn

    def filter_new_clarifications(
        self,
        candidates: list[ClarificationRequest],
        already_asked_keys: set[str],
    ) -> list[ClarificationRequest]:
        out: list[ClarificationRequest] = []
        seen_turn: set[str] = set()
        for c in candidates:
            key = f"{c.reason}:{c.trigger_text.strip().lower()}"
            if key in already_asked_keys or key in seen_turn:
                continue
            seen_turn.add(key)
            out.append(c)
            if len(out) >= self.max_per_turn:
                break
        return out
