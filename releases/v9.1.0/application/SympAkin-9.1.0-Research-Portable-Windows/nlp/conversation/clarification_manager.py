"""Targeted Clarification Manager with Explicit Loop Prevention (Sections 21 & 22)."""

from __future__ import annotations

from typing import Any

from nlp.conversation.schemas import ReferenceResolution

CLARIFICATION_CATEGORIES = (
    "AMBIGUOUS_SYMPTOM",
    "AMBIGUOUS_ANATOMY",
    "AMBIGUOUS_LATERALITY",
    "AMBIGUOUS_ASSERTION",
    "AMBIGUOUS_DURATION",
    "AMBIGUOUS_MEASUREMENT_UNIT",
    "AMBIGUOUS_REFERENCE",
    "AMBIGUOUS_CATEGORICAL_ANSWER",
    "CONFLICTING_OBSERVATIONS",
    "UNSUPPORTED_EVIDENCE_MAPPING",
)


def classify_clarification_category(reason: str) -> str:
    r = reason.upper()
    if "REFERENCE" in r or "ANAPHORA" in r:
        return "AMBIGUOUS_REFERENCE"
    if "LATERALITY" in r:
        return "AMBIGUOUS_LATERALITY"
    if "ANATOM" in r:
        return "AMBIGUOUS_ANATOMY"
    if "ASSERTION" in r or "DISAGREEMENT" in r or "CONTRADICT" in r:
        return "AMBIGUOUS_ASSERTION" if "ASSERTION" in r else "CONFLICTING_OBSERVATIONS"
    if "DURATION" in r:
        return "AMBIGUOUS_DURATION"
    if "MEASUREMENT" in r or "UNIT" in r:
        return "AMBIGUOUS_MEASUREMENT_UNIT"
    if "CATEGORICAL" in r:
        return "AMBIGUOUS_CATEGORICAL_ANSWER"
    if "UNSUPPORTED" in r:
        return "UNSUPPORTED_EVIDENCE_MAPPING"
    return "AMBIGUOUS_SYMPTOM"


def select_next_clarification(
    conv: dict[str, Any],
    pending_clars: list[dict[str, Any]],
    ambiguous_refs: list[ReferenceResolution],
    contradictions: list[dict[str, Any]],
    max_attempts: int = 2,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Choose at most ONE highest-priority clarification respecting loop caps; mark exhausted ambiguities unresolved."""
    attempts: dict[str, int] = conv.setdefault("clarification_attempts", {})
    unresolved: list[dict[str, Any]] = conv.setdefault("unresolved_ambiguities", [])

    # 1. Contradictions take highest non-safety clarification precedence
    if contradictions:
        c0 = contradictions[0]
        key = f"CONFLICT:{c0.get('evidence_id') or c0.get('concept')}"
        cnt = attempts.get(key, 0)
        if cnt < max_attempts:
            attempts[key] = cnt + 1
            return {
                "clarification_id": f"clar_conflict_{cnt + 1}",
                "category": "CONFLICTING_OBSERVATIONS",
                "trigger_text": str(c0.get("concept", "")),
                "prompt": c0["clarification_prompt"],
                "options": [
                    {"label": f"Present ({c0.get('concept')})", "value": "PRESENT"},
                    {"label": f"Absent ({c0.get('concept')})", "value": "ABSENT"},
                    {"label": "Not sure / Skip", "value": "UNKNOWN"},
                ],
                "attempt": cnt + 1,
                "max_attempts": max_attempts,
            }, pending_clars
        unresolved.append({"key": key, "reason": "CLARIFICATION_LOOP_CAPPED", "detail": c0.get("concept")})

    # 2. Ambiguous anaphora ("it", "that pain" with >1 candidate symptom)
    if ambiguous_refs:
        r0 = ambiguous_refs[0]
        key = f"REF:{r0.reference_phrase}:{'|'.join(r0.candidates[:2])}"
        cnt = attempts.get(key, 0)
        if cnt < max_attempts:
            attempts[key] = cnt + 1
            opts = [{"label": c} for c in r0.candidates[:4]] + [{"label": "Other / Not sure"}]
            return {
                "clarification_id": f"clar_ref_{cnt + 1}",
                "category": "AMBIGUOUS_REFERENCE",
                "trigger_text": r0.reference_phrase,
                "prompt": f"When you said '{r0.reference_phrase}', were you referring to {' or '.join(r0.candidates[:3])}?",
                "options": opts,
                "attempt": cnt + 1,
                "max_attempts": max_attempts,
            }, pending_clars
        unresolved.append({"key": key, "reason": "REFERENCE_LOOP_CAPPED", "candidates": r0.candidates})

    # 3. NLP / Concept clarifications from pending_clarifications
    remaining: list[dict[str, Any]] = []
    chosen: dict[str, Any] | None = None
    for c in pending_clars:
        key = f"{c.get('reason', 'AMBIG')}:{str(c.get('trigger_text', '')).strip().lower()}"
        cnt = attempts.get(key, 0)
        if cnt >= max_attempts:
            unresolved.append({"key": key, "reason": "CLARIFICATION_LOOP_CAPPED", "trigger_text": c.get("trigger_text")})
            continue
        if chosen is None:
            attempts[key] = cnt + 1
            opts = list(c.get("options") or [])
            if not any(str(o.get("label", "")).lower().startswith(("other", "not sure")) for o in opts):
                opts.append({"label": "Other / Not sure"})
            chosen = {
                **c,
                "category": classify_clarification_category(str(c.get("reason", ""))),
                "options": opts,
                "attempt": cnt + 1,
                "max_attempts": max_attempts,
            }
        else:
            remaining.append(c)
    return chosen, remaining
