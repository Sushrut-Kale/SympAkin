"""Explicit Correction Classifier & Safe Pending-Proposal Mutation Plan (Section 17)."""

from __future__ import annotations

import re
from typing import Any

from nlp.attributes.attribute_extractor import extract_clause_attributes
from nlp.conversation.schemas import ReferenceResolution

TEMPORAL_CHANGE_RE = re.compile(r"\b(?:now|just started|developed|started today|since today|gone away|resolved now|stopped|cleared up)\b", re.IGNORECASE)
EXPLICIT_CORRECTION_RE = re.compile(r"\b(?:actually|i meant|sorry|correction|not the (?:left|right)|instead of|i said\b.*\bnot)\b", re.IGNORECASE)
REPLACED_PAIR_RE = re.compile(r"\bi said\s+([a-z\s]{2,25}?),\s*not\s+([a-z\s]{2,25})\b", re.IGNORECASE)


def analyze_correction(
    user_text: str,
    context: dict[str, Any],
    nlp_out: dict[str, Any],
    ref_resolutions: list[ReferenceResolution],
) -> dict[str, Any]:
    """Distinguish pending-proposal corrections, confirmed-evidence corrections, attribute updates & temporal changes."""
    low = user_text.strip().lower()
    attrs = extract_clause_attributes(low)
    pending_props = list(context.get("pending_proposals") or [])
    confirmed_obs = dict(context.get("confirmed_observations") or {})
    is_temporal_evolution = bool(TEMPORAL_CHANGE_RE.search(low) and not re.search(r"\bi meant\b|\bi said\b", low))

    target_proposals: list[dict[str, Any]] = []
    target_confirmed_eids: list[str] = []
    new_symptom_replacements: list[str] = []

    m_rep = REPLACED_PAIR_RE.search(low)
    if m_rep:
        wanted = m_rep.group(1).strip()
        wrong = m_rep.group(2).strip()
        new_symptom_replacements.append(wanted)
        # Check if wrong matches any pending proposal or confirmed evidence
        for p in pending_props:
            span_txt = str((p.get("original_span") or {}).get("text", "")).lower()
            if wrong in span_txt:
                target_proposals.append({"proposal_id": p["proposal_id"], "action": "REJECT", "reason": f"User said '{wanted}', not '{wrong}'"})

    for u in nlp_out.get("accepted_evidence") or []:
        eid = u["evidence_id"]
        pst = u["presence_status"]
        matched_p = next((p for p in pending_props if p["evidence_id"] == eid), None)
        if matched_p is not None:
            target_proposals.append({
                "proposal_id": matched_p["proposal_id"],
                "evidence_id": eid,
                "action": "CORRECT",
                "presence_status": pst,
                "value": u.get("value"),
            })
        elif eid in confirmed_obs:
            old_pst = confirmed_obs[eid].get("presence_status")
            if old_pst != pst or u.get("value") != confirmed_obs[eid].get("value"):
                target_confirmed_eids.append(eid)

    # Active-question or reference-based attribute correction ("I meant two weeks, not two days" / "mild, not severe")
    attr_target = None
    if ref_resolutions and not ref_resolutions[0].ambiguous:
        attr_target = ref_resolutions[0].resolved_entity or ref_resolutions[0].resolved_evidence_id
    elif context.get("active_symptom"):
        attr_target = context["active_symptom"].get("evidence_id") or context["active_symptom"].get("canonical_name")

    corr_kind = "NO_CORRECTION"
    if target_proposals:
        corr_kind = "PENDING_PROPOSAL_CORRECTION"
    elif target_confirmed_eids:
        corr_kind = "TEMPORAL_EVOLUTION_UPDATE" if is_temporal_evolution else "CONFIRMED_EVIDENCE_CORRECTION"
    elif attrs and (EXPLICIT_CORRECTION_RE.search(low) or is_temporal_evolution):
        corr_kind = "ATTRIBUTE_CORRECTION"
    elif EXPLICIT_CORRECTION_RE.search(low) or new_symptom_replacements:
        corr_kind = "NEW_CORRECTION_PROPOSAL"

    return {
        "correction_kind": corr_kind,
        "is_temporal_change": is_temporal_evolution,
        "requires_confirmation": corr_kind != "NO_CORRECTION",
        "pending_proposal_updates": target_proposals,
        "confirmed_eids_impacted": target_confirmed_eids,
        "updated_attributes": attrs,
        "attribute_target": attr_target,
        "replacement_mentions": new_symptom_replacements,
    }
