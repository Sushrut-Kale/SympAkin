"""Contextual Reference & Anaphora Resolver Without Ambiguous Guessing (Section 16)."""

from __future__ import annotations

import re
from typing import Any

from nlp.conversation.schemas import ReferenceResolution

AMBIGUOUS_PRONOUN_RE = re.compile(r"\b(?:it|that|this|the symptom|the same symptom|that pain|this pain|the pain)\b", re.IGNORECASE)
FIRST_ONE_RE = re.compile(r"\b(?:the first one|first one|first symptom)\b", re.IGNORECASE)
SECOND_ONE_RE = re.compile(r"\b(?:the second one|second one|last one|latter)\b", re.IGNORECASE)
BOTH_NEITHER_RE = re.compile(r"\b(both|neither)\b", re.IGNORECASE)
SIDE_REF_RE = re.compile(r"\bthe\s+(left|right)\s+one\b", re.IGNORECASE)
PREV_Q_RE = re.compile(r"\b(?:the previous question|last question|previous one)\b", re.IGNORECASE)
NAMED_REF_RE = re.compile(r"\bthe\s+([a-z][a-z\s]{2,25})\b", re.IGNORECASE)


def resolve_references(
    message: str,
    context: dict[str, Any],
) -> list[ReferenceResolution]:
    """Resolve anaphoric expressions against active symptom anchors; refuse guessing when ambiguous."""
    low = message.strip().lower()
    anchors: list[dict[str, Any]] = list(context.get("candidate_anchors") or [])
    last_turn_anchors: list[dict[str, Any]] = list(context.get("last_turn_anchors") or [])
    active_symptom: dict[str, Any] | None = context.get("active_symptom")
    active_q = context.get("active_question")
    results: list[ReferenceResolution] = []

    # 1. Explicit ordinal or dual selection ("the first one", "both", "neither")
    if FIRST_ONE_RE.search(low) and anchors:
        tgt = (last_turn_anchors[0] if last_turn_anchors else anchors[0])
        results.append(ReferenceResolution(
            reference_phrase="the first one",
            resolved_entity=tgt.get("canonical_name") or tgt.get("mention"),
            resolved_evidence_id=tgt.get("evidence_id"),
            resolved_concept_id=tgt.get("canonical_id"),
            ambiguous=False,
            confidence=0.88,
            provenance="ordinal_first_anchor",
        ))
        return results

    if SECOND_ONE_RE.search(low) and len(last_turn_anchors or anchors) >= 2:
        pool = last_turn_anchors if len(last_turn_anchors) >= 2 else anchors
        tgt = pool[1]
        results.append(ReferenceResolution(
            reference_phrase="the second one",
            resolved_entity=tgt.get("canonical_name") or tgt.get("mention"),
            resolved_evidence_id=tgt.get("evidence_id"),
            resolved_concept_id=tgt.get("canonical_id"),
            ambiguous=False,
            confidence=0.88,
            provenance="ordinal_second_anchor",
        ))
        return results

    m_bn = BOTH_NEITHER_RE.search(low)
    if m_bn:
        pool = last_turn_anchors if len(last_turn_anchors) >= 2 else anchors[-2:]
        if len(pool) >= 2:
            for a in pool[:2]:
                results.append(ReferenceResolution(
                    reference_phrase=m_bn.group(1).lower(),
                    resolved_entity=a.get("canonical_name") or a.get("mention"),
                    resolved_evidence_id=a.get("evidence_id"),
                    resolved_concept_id=a.get("canonical_id"),
                    ambiguous=False,
                    confidence=0.86,
                    provenance="dual_group_reference",
                ))
            return results

    # 2. Laterality reference ("the left one" / "the right one")
    m_side = SIDE_REF_RE.search(low)
    if m_side:
        side = m_side.group(1).lower()
        side_matches = [a for a in anchors if side in str(a.get("mention", "")).lower() or side in str(a.get("canonical_name", "")).lower()]
        if len(side_matches) == 1:
            tgt = side_matches[0]
            results.append(ReferenceResolution(
                reference_phrase=m_side.group(0),
                resolved_entity=tgt.get("canonical_name") or tgt.get("mention"),
                resolved_evidence_id=tgt.get("evidence_id"),
                resolved_concept_id=tgt.get("canonical_id"),
                ambiguous=False,
                confidence=0.87,
                provenance="laterality_anchor_match",
            ))
            return results

    # 3. Direct noun phrase reference ("the headache", "the cough")
    for m_nm in NAMED_REF_RE.finditer(low):
        noun = m_nm.group(1).strip()
        if noun in ("pain", "symptom", "same symptom", "previous question", "last question", "first one", "second one", "left side", "right side"):
            continue
        matched = [
            a for a in anchors
            if noun in str(a.get("mention", "")).lower() or noun in str(a.get("canonical_name", "")).lower()
        ]
        if len(matched) == 1:
            tgt = matched[-1]
            results.append(ReferenceResolution(
                reference_phrase=f"the {noun}",
                resolved_entity=tgt.get("canonical_name") or tgt.get("mention"),
                resolved_evidence_id=tgt.get("evidence_id"),
                resolved_concept_id=tgt.get("canonical_id"),
                ambiguous=False,
                confidence=0.92,
                provenance="lexical_anchor_match",
            ))

    if results:
        return results

    # 4. Previous question reference
    if PREV_Q_RE.search(low) and active_q:
        results.append(ReferenceResolution(
            reference_phrase="the previous question",
            resolved_entity=active_q.get("question_text"),
            resolved_evidence_id=active_q.get("evidence_id"),
            resolved_concept_id=active_q.get("evidence_id"),
            ambiguous=False,
            confidence=0.90,
            provenance="active_question_pointer",
        ))
        return results

    # 5. Unqualified pronoun ("it", "that", "this pain") — safe ONLY if single unambiguous active anchor!
    m_pro = AMBIGUOUS_PRONOUN_RE.search(low)
    if m_pro:
        # Exclude empty impersonal idioms like "what is it" / "it hurts" ONLY when 1 or >1 anchors clarify
        phrase = m_pro.group(0).lower()
        if len(last_turn_anchors) > 1:
            cands = [str(a.get("canonical_name") or a.get("mention")) for a in last_turn_anchors]
            results.append(ReferenceResolution(
                reference_phrase=phrase,
                resolved_entity=None,
                resolved_evidence_id=None,
                resolved_concept_id=None,
                ambiguous=True,
                candidates=cands,
                confidence=0.0,
                provenance="ambiguous_multiple_recent_anchors",
            ))
            return results
        if active_symptom is not None:
            results.append(ReferenceResolution(
                reference_phrase=phrase,
                resolved_entity=active_symptom.get("canonical_name") or active_symptom.get("mention"),
                resolved_evidence_id=active_symptom.get("evidence_id"),
                resolved_concept_id=active_symptom.get("canonical_id"),
                ambiguous=False,
                confidence=0.89,
                provenance="single_active_symptom_anchor",
            ))
            return results
        if len(anchors) == 1:
            tgt = anchors[0]
            results.append(ReferenceResolution(
                reference_phrase=phrase,
                resolved_entity=tgt.get("canonical_name") or tgt.get("mention"),
                resolved_evidence_id=tgt.get("evidence_id"),
                resolved_concept_id=tgt.get("canonical_id"),
                ambiguous=False,
                confidence=0.86,
                provenance="single_session_anchor",
            ))
            return results
        if len(anchors) > 1:
            cands = [str(a.get("canonical_name") or a.get("mention")) for a in anchors[-3:]]
            results.append(ReferenceResolution(
                reference_phrase=phrase,
                resolved_entity=None,
                resolved_evidence_id=None,
                resolved_concept_id=None,
                ambiguous=True,
                candidates=cands,
                confidence=0.0,
                provenance="ambiguous_multi_anchor_history",
            ))
            return results

    return results
