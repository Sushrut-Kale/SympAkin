"""Contextual Answer Interpreter Linking Patient Replies to Active Questions & Anchors (Section 13)."""

from __future__ import annotations

import re
from typing import Any

from nlp.attributes.attribute_extractor import extract_clause_attributes
from nlp.conversation.schemas import ReferenceResolution

SIDE_RE = re.compile(r"\b(left|right|bilateral|both sides?)\b", re.IGNORECASE)
NOT_REALLY_RE = re.compile(r"\b(?:not really|barely|a little bit|sort of|kind of|sometimes|hardly)\b", re.IGNORECASE)


def interpret_contextual_answer(
    user_text: str,
    active_question: dict[str, Any] | None,
    nlp_out: dict[str, Any],
    ref_resolutions: list[ReferenceResolution],
    active_symptom: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine NLP answer_parse + attributes + anaphora + active_question metadata without losing extra info."""
    low = user_text.strip().lower()
    ans_p = dict(nlp_out.get("answer_parse") or {})
    attrs = extract_clause_attributes(low)
    ambiguous_refs = [r for r in ref_resolutions if r.ambiguous]
    resolved_refs = [r for r in ref_resolutions if not r.ambiguous]

    # Guard: "Not really." against a binary question -> UNCERTAIN + clarification (never automatic ABSENT!)
    hedged_uncertain = bool(NOT_REALLY_RE.search(low))
    if hedged_uncertain and active_question and active_question.get("data_type") == "B":
        ans_p["presence_status"] = "UNCERTAIN"
        ans_p["is_ambiguous"] = True
        ans_p["clarification_prompt"] = f"When you say '{user_text.strip()}', should I mark '{active_question.get('question_text')}' as present, absent, or uncertain?"

    # Link laterality ("On the left side") to active pain observation / E_55 location if matching value_meaning exists
    laterality_match = SIDE_RE.search(low)
    linked_location_value: str | None = None
    if laterality_match and active_question and active_question.get("evidence_id") == "E_55":
        side_tok = "(L)" if "left" in laterality_match.group(1).lower() else ("(R)" if "right" in laterality_match.group(1).lower() else "")
        vm = active_question.get("value_meaning") or {}
        for code, meaning in vm.items():
            mtxt = meaning.get("en", "") if isinstance(meaning, dict) else str(meaning)
            if side_tok and side_tok in mtxt and any(w in mtxt.lower() for w in low.split()):
                linked_location_value = code
                break

    # Link duration/severity/attribute updates directly to resolved anchor or active symptom
    target_anchor_name = None
    target_evidence_id = None
    if resolved_refs:
        target_anchor_name = resolved_refs[0].resolved_entity
        target_evidence_id = resolved_refs[0].resolved_evidence_id
    elif active_symptom:
        target_anchor_name = active_symptom.get("canonical_name") or active_symptom.get("mention")
        target_evidence_id = active_symptom.get("evidence_id")
    elif active_question:
        target_anchor_name = active_question.get("question_text")
        target_evidence_id = active_question.get("evidence_id")

    extra_accepted = list(nlp_out.get("accepted_evidence") or [])
    if active_question and ans_p.get("presence_status") in ("PRESENT", "ABSENT"):
        if linked_location_value:
            ans_p["value"] = linked_location_value
            ans_p["presence_status"] = "PRESENT"

    # Guard: duration/temperature numerical answers ("two days ago") referring to a prior anchor MUST NOT corrupt an unrelated C/M active question!
    aq_valid_for_ans = True
    if active_question and ans_p:
        dtype = str(active_question.get("data_type", "B")).upper()
        poss = [str(v) for v in (active_question.get("possible_values") or [])]
        val = ans_p.get("value")
        if dtype in ("C", "M") and poss and val is not None and str(val) not in poss:
            aq_valid_for_ans = False
        elif resolved_refs and resolved_refs[0].resolved_evidence_id and resolved_refs[0].resolved_evidence_id != active_question.get("evidence_id") and ans_p.get("parsed_type") == "NUMERICAL":
            aq_valid_for_ans = False

    return {
        "active_question_evidence_id": active_question.get("evidence_id") if active_question else None,
        "active_question_answer": (ans_p if (active_question and aq_valid_for_ans) else None),
        "hedged_requires_clarification": hedged_uncertain,
        "linked_attributes": attrs,
        "linked_attribute_target_name": target_anchor_name,
        "linked_attribute_evidence_id": target_evidence_id,
        "ambiguous_references": ambiguous_refs,
        "additional_accepted_evidence": extra_accepted,
    }
