"""Contradiction Detector Separating True Conflicts From Legitimate Temporal Evolution (Section 18)."""

from __future__ import annotations

import re
from typing import Any

TEMPORAL_SHIFT_RE = re.compile(r"\b(?:now|just started|developed today|since today|earlier|previously|used to|last week|yesterday)\b", re.IGNORECASE)


def detect_contradictions(
    user_text: str,
    proposed_items: list[dict[str, Any]],
    confirmed_observations: dict[str, dict[str, Any]],
    confirmed_attributes: dict[str, dict[str, Any]],
    nlp_out: dict[str, Any],
) -> list[dict[str, Any]]:
    """Detect conflicts between newly extracted evidence/attributes and confirmed/same-turn evidence."""
    conflicts: list[dict[str, Any]] = []
    has_temporal_cue = bool(TEMPORAL_SHIFT_RE.search(user_text))

    # 1. Same-utterance contradiction (e.g., "I have fever but I do not have a fever")
    seen_turn: dict[str, str] = {}
    for ent in nlp_out.get("extracted_entities") or []:
        eid = ent.get("backend_evidence_id") or ent.get("canonical_id") or ent.get("normalized_text")
        ass = ent.get("assertion")
        if eid and ass in ("PRESENT", "ABSENT"):
            if eid in seen_turn and seen_turn[eid] != ass:
                conflicts.append({
                    "conflict_type": "SAME_TURN_POLARITY_CONFLICT",
                    "evidence_id": ent.get("backend_evidence_id"),
                    "concept": ent.get("canonical_name") or ent.get("mention_text"),
                    "prior_value": seen_turn[eid],
                    "new_value": ass,
                    "is_temporal_evolution": False,
                    "clarification_prompt": f"You mentioned '{ent.get('mention_text')}' as both {seen_turn[eid].lower()} and {ass.lower()}. Which is accurate right now?",
                })
            else:
                seen_turn[eid] = ass

    # 2. Conflict against already-confirmed session evidence
    for p in proposed_items:
        eid = p["evidence_id"]
        new_ass = p["proposed_assertion"]
        new_val = p.get("proposed_value")
        if eid in confirmed_observations:
            old_obs = confirmed_observations[eid]
            old_ass = old_obs.get("presence_status")
            old_val = old_obs.get("value")
            if old_ass in ("PRESENT", "ABSENT") and new_ass in ("PRESENT", "ABSENT") and old_ass != new_ass:
                conflicts.append({
                    "conflict_type": "TEMPORAL_STATUS_CHANGE" if has_temporal_cue else "CONFIRMED_EVIDENCE_POLARITY_CONFLICT",
                    "evidence_id": eid,
                    "concept": (p.get("original_span") or {}).get("text") or eid,
                    "prior_value": old_ass,
                    "new_value": new_ass,
                    "is_temporal_evolution": has_temporal_cue,
                    "clarification_prompt": (
                        f"Earlier this was recorded as {old_ass.lower()}, and now you mention {new_ass.lower()}. Has this changed since earlier, or should I update the record?"
                    ),
                })
            elif old_val is not None and new_val is not None and str(old_val) != str(new_val):
                conflicts.append({
                    "conflict_type": "CONFIRMED_VALUE_CONFLICT",
                    "evidence_id": eid,
                    "concept": eid,
                    "prior_value": str(old_val),
                    "new_value": str(new_val),
                    "is_temporal_evolution": False,
                    "clarification_prompt": f"Earlier value was '{old_val}', and now '{new_val}' was detected. Should I keep '{old_val}' or update to '{new_val}'?",
                })

        # Check duration/severity/laterality conflicts against confirmed attributes
        new_attrs = p.get("clinical_attributes") or {}
        old_attrs = confirmed_attributes.get(eid) or {}
        for k in ("duration", "severity", "laterality", "body_location"):
            if new_attrs.get(k) and old_attrs.get(k) and str(new_attrs[k]).lower() != str(old_attrs[k]).lower():
                conflicts.append({
                    "conflict_type": f"ATTRIBUTE_{k.upper()}_CONFLICT",
                    "evidence_id": eid,
                    "concept": (p.get("original_span") or {}).get("text") or eid,
                    "prior_value": str(old_attrs[k]),
                    "new_value": str(new_attrs[k]),
                    "is_temporal_evolution": False,
                    "clarification_prompt": f"Earlier '{k}' was '{old_attrs[k]}', and now '{new_attrs[k]}'. Which is accurate?",
                })

    return conflicts
