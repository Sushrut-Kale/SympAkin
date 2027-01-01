"""Adaptive Medical Question Orchestrator Grounded Strictly in EIG + 223 DDXPlus Schemas (Sections 23, 25, 26)."""

from __future__ import annotations

from typing import Any

from backend.app.questioning.eig_policy import filter_eligible_evidences, select_next_question_eig

PLAIN_LANGUAGE_TEMPLATES: dict[str, str] = {
    "E_91": "Have you had a fever (measured or felt hot)?",
    "E_201": "Do you currently have a cough?",
    "E_53": "Are you experiencing pain anywhere related to why you are seeking care?",
    "E_55": "Where on your body are you feeling the pain?",
    "E_54": "How would you describe what the pain feels like (for example sharp, burning, heavy, or cramping)?",
    "E_56": "On a scale from 0 to 10, how severe is your pain right now?",
    "E_66": "Are you experiencing shortness of breath or difficulty breathing?",
    "E_148": "Have you felt nauseous or felt like vomiting?",
    "E_78": "Have you had diarrhea?",
    "E_181": "Do you have a sore throat?",
    "E_79": "Are you feeling dizzy or lightheaded?",
}


def format_controlled_question(
    raw_q: dict[str, Any] | None,
    evidence_questions: dict[str, Any],
) -> dict[str, Any] | None:
    """Wrap validated EIG question with plain-language display variant while retaining exact schema & provenance."""
    if raw_q is None:
        return None
    eid = raw_q["evidence_id"]
    em = evidence_questions.get(eid) or {}
    orig_text = str(raw_q.get("question_text") or em.get("question_en") or eid)
    dtype = str(raw_q.get("data_type") or em.get("data_type") or "B")
    poss = list(raw_q.get("possible_values") or em.get("possible_values") or [])
    vm = em.get("value_meaning") or {}

    options_display = []
    for code in poss[:12]:
        meaning = vm.get(str(code))
        lbl = str(meaning.get("en") if isinstance(meaning, dict) else meaning) if meaning else str(code)
        options_display.append({"code": code, "label": lbl})

    display_text = PLAIN_LANGUAGE_TEMPLATES.get(eid, orig_text)
    qtype_label = {
        "B": "BINARY",
        "C": "CATEGORICAL",
        "M": "MULTI_SELECT",
    }.get(dtype, dtype)

    return {
        "question_id": f"ddxplus_v2_{eid}",
        "evidence_id": eid,
        "question_text": orig_text,
        "displayed_question": display_text,
        "data_type": dtype,
        "question_type": qtype_label,
        "possible_values": poss,
        "allowed_answers_display": options_display,
        "expected_information_gain_bits": raw_q.get("expected_information_gain_bits", 0.0),
        "reason": raw_q.get("reason", ""),
        "language": "en",
        "provenance": "ddxplus_verified_schema_223",
        "license_tier": "unrestricted",
    }


def orchestrate_next_eig_question(
    assessment_service: Any,
    probs: Any,
    observed_answers: dict[str, Any],
    skipped_eids: list[str],
    asked_history: list[dict[str, Any]],
    age: float | None,
    sex: str | None,
) -> dict[str, Any] | None:
    """Select next highest-EIG eligible question skipping confirmed, skipped, and already-asked items."""
    already_asked = {q.get("evidence_id") for q in asked_history if q.get("evidence_id")} | set(skipped_eids)
    masked = dict(observed_answers)
    for sid in already_asked:
        masked.setdefault(sid, {"presence_status": "UNKNOWN", "value": None})

    eligible = filter_eligible_evidences(
        assessment_service.base_evidences,
        assessment_service.evidence_questions,
        masked,
        age,
        sex,
    )
    cand = select_next_question_eig(
        probs,
        eligible,
        assessment_service.base_ev_to_idx,
        assessment_service.p_base_given_d,
        assessment_service.evidence_questions,
    )
    formatted = assessment_service._format_question(cand)
    return format_controlled_question(formatted, assessment_service.evidence_questions)
