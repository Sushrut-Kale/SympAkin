"""Grounded Deterministic Natural-Language Response Generator (Sections 20, 27, 29, 30, 35)."""

from __future__ import annotations

from typing import Any

from nlp.conversation.confirmation_manager import format_proposal_summary_lines
from nlp.conversation.response_templates import STATIC_TEMPLATES, TEMPLATE_VERSION
from nlp.conversation.schemas import DialogueState, ResponseType


def build_structured_summary_payload(
    sess_row: dict[str, Any],
    evidence_questions: dict[str, Any],
) -> dict[str, Any]:
    """Build Section 30 summary keeping pending, confirmed, unsupported, historical & uncertain strictly distinct."""
    payload = sess_row["payload"]
    conv = payload.get("conversation") or {}
    observed = payload.get("observed_answers") or {}

    confirmed_present: list[dict[str, Any]] = []
    confirmed_absent: list[dict[str, Any]] = []
    uncertain: list[dict[str, Any]] = []
    for eid, ans in observed.items():
        em = evidence_questions.get(eid) or {}
        rec = {
            "evidence_id": eid,
            "question_en": em.get("question_en", eid),
            "presence_status": ans.get("presence_status"),
            "value": ans.get("value"),
        }
        st = str(ans.get("presence_status", "")).upper()
        if st == "PRESENT":
            confirmed_present.append(rec)
        elif st == "ABSENT":
            confirmed_absent.append(rec)
        else:
            uncertain.append(rec)

    pending_props = [
        p for p in (payload.get("pending_proposals") or [])
        if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")
    ]
    return {
        "session_id": sess_row["session_id"],
        "initial_complaint": payload.get("chief_complaint") or "[not yet submitted]",
        "confirmed_present_symptoms": confirmed_present,
        "confirmed_absent_symptoms": confirmed_absent,
        "confirmed_clinical_attributes": conv.get("confirmed_attributes", {}),
        "uncertain_observations": uncertain,
        "historical_observations": [u for u in (conv.get("historical_mentions") or [])],
        "unsupported_observations": list(conv.get("unsupported_concepts") or []),
        "pending_unconfirmed_proposals": pending_props,
        "unresolved_ambiguities": list(conv.get("unresolved_ambiguities") or []),
        "confirmed_corrections": list(conv.get("patient_corrections") or []),
        "safety_status": payload.get("safety_screen", {}),
        "assessment_completeness": sess_row["state"],
        "research_disclaimer": "Research prototype only; not a clinically validated diagnosis.",
    }


def generate_grounded_response(
    dialogue_state: DialogueState,
    response_type: ResponseType,
    pending_proposals: list[dict[str, Any]],
    pending_question: dict[str, Any] | None,
    clarification_req: dict[str, Any] | None,
    unsupported_concepts: list[dict[str, Any]],
    evidence_questions: dict[str, Any],
    safety_screen: dict[str, Any],
    custom_note: str | None = None,
    differential_top: list[dict[str, Any]] | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """Return (assistant_message, speech_friendly_text, presentation_metadata) strictly grounded in validated state."""
    parts: list[str] = []

    if response_type == ResponseType.SAFETY_ESCALATION or dialogue_state == DialogueState.ESCALATION_REQUIRED:
        rules = ", ".join(r.get("rule_id", "") for r in (safety_screen.get("triggered_rules") or []))
        msg = STATIC_TEMPLATES[ResponseType.SAFETY_ESCALATION]
        if rules:
            msg += f" (Triggered safety check: {rules}; status requires clinician review)."
        parts.append(msg)
    elif response_type == ResponseType.EVIDENCE_CONFIRMATION and pending_proposals:
        lines = format_proposal_summary_lines(pending_proposals, evidence_questions)
        parts.append("\n".join(lines) + "\nPlease confirm or correct " + ("this observation." if len(lines) == 1 else "these observations."))
    elif response_type == ResponseType.CLARIFICATION and clarification_req:
        parts.append(str(clarification_req.get("prompt") or "Could you clarify what you meant?"))
    elif response_type == ResponseType.CONTRADICTION_RESOLUTION and clarification_req:
        parts.append(str(clarification_req.get("prompt") or "Could you clarify this conflicting detail?"))
    elif response_type == ResponseType.MEDICAL_QUESTION and pending_question:
        if custom_note:
            parts.append(custom_note)
        q_disp = pending_question.get("displayed_question") or pending_question.get("question_text")
        opts = pending_question.get("allowed_answers_display") or []
        if opts:
            opt_txt = ", ".join(o["label"] for o in opts[:6])
            parts.append(f"{q_disp} (Options include: {opt_txt})")
        else:
            parts.append(str(q_disp))
    elif response_type in STATIC_TEMPLATES:
        if custom_note:
            parts.append(custom_note)
        parts.append(STATIC_TEMPLATES[response_type])
    elif custom_note:
        parts.append(custom_note)
    else:
        parts.append(STATIC_TEMPLATES[ResponseType.INITIAL_COMPLAINT_REQUEST])

    if unsupported_concepts and dialogue_state != DialogueState.ESCALATION_REQUIRED:
        names = ", ".join(sorted({str(u.get("mention_text") or u.get("canonical_name") or "") for u in unsupported_concepts if u.get("mention_text") or u.get("canonical_name")})[:4])
        if names:
            parts.append(
                f"Note: '{names}' was recognized and recorded as an unsupported observation outside the 49-condition Bayesian research model (not converted into a diagnosis)."
            )

    if response_type == ResponseType.SESSION_COMPLETION and differential_top:
        top_names = "; ".join(f"{c['canonical_name']} (research score={c['calibrated_benchmark_score']:.3f})" for c in differential_top[:3])
        parts.append(f"Top research model matches: {top_names}. These scores are NOT clinically validated diagnoses.")

    assistant_msg = "\n\n".join(p for p in parts if p).strip()
    speech_txt = assistant_msg.replace("\n- ", ". ").replace("\n\n", " ").replace("\n", " ").strip()
    pres_meta = {
        "template_version": TEMPLATE_VERSION,
        "ui_mode": dialogue_state.value,
        "show_confirmation_cards": bool(pending_proposals and dialogue_state == DialogueState.AWAITING_EVIDENCE_CONFIRMATION),
        "confirmation_card_count": len(pending_proposals),
        "show_clarification_choices": bool(clarification_req and dialogue_state in (DialogueState.AWAITING_CLARIFICATION, DialogueState.RESOLVING_CONTRADICTION)),
        "question_type": pending_question.get("question_type") if pending_question else None,
        "question_options": pending_question.get("allowed_answers_display", []) if pending_question else [],
        "safety_interrupted": dialogue_state == DialogueState.ESCALATION_REQUIRED,
        "paused": dialogue_state == DialogueState.ASSESSMENT_PAUSED,
        "completed": dialogue_state in (DialogueState.ASSESSMENT_COMPLETE, DialogueState.INSUFFICIENT_INFORMATION, DialogueState.SESSION_TERMINATED),
    }
    return assistant_msg, speech_txt, pres_meta
