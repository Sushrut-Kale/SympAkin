"""Confirmation-First Conversation Manager Bound Strictly to Proposal IDs & Revision (Sections 19 & 20)."""

from __future__ import annotations

import re
from typing import Any

from nlp.conversation.schemas import PatientIntent

CANCEL_CONFIRM_RE = re.compile(r"\b(?:cancel|never mind|hold off|wait a minute)\b", re.IGNORECASE)
SELECTIVE_NOT_RE = re.compile(r"\bno\s+([a-z\s]{2,25})\b|\bnot\s+([a-z\s]{2,25})\b", re.IGNORECASE)


def build_confirmation_batch_from_turn(
    user_text: str,
    intents: list[PatientIntent],
    pending_proposals: list[dict[str, Any]],
    explicit_actions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Translate explicit actions or contextual confirmation replies strictly over DISPLAYED pending_proposals."""
    if explicit_actions:
        return {
            "mode": "PROCESS_ITEMS",
            "items": list(explicit_actions),
            "cancelled": False,
        }

    if not pending_proposals:
        return {"mode": "NONE", "items": [], "cancelled": False}

    if CANCEL_CONFIRM_RE.search(user_text):
        return {"mode": "CANCEL", "items": [], "cancelled": True}

    if PatientIntent.CONFIRM_ALL in intents:
        # Bind explicitly to every currently active pending proposal ID (never future/unpresented items!)
        return {
            "mode": "PROCESS_ITEMS",
            "items": [{"proposal_id": p["proposal_id"], "action": "CONFIRM"} for p in pending_proposals],
            "cancelled": False,
        }

    if PatientIntent.REJECT_PROPOSAL in intents:
        low = user_text.lower()
        # Check if user targeted a single specific proposal span ("reject headache") vs rejecting whole batch ("reject all")
        matched_ids = [
            p["proposal_id"]
            for p in pending_proposals
            if str((p.get("original_span") or {}).get("text", "")).strip().lower() in low
        ]
        if matched_ids:
            return {
                "mode": "PROCESS_ITEMS",
                "items": [{"proposal_id": pid, "action": "REJECT"} for pid in matched_ids],
                "cancelled": False,
            }
        return {
            "mode": "PROCESS_ITEMS",
            "items": [{"proposal_id": p["proposal_id"], "action": "REJECT"} for p in pending_proposals],
            "cancelled": False,
        }

    return {"mode": "NONE", "items": [], "cancelled": False}


def format_proposal_summary_lines(proposals: list[dict[str, Any]], evidence_questions: dict[str, Any]) -> list[str]:
    """Build concise, patient-readable confirmation items without inventing unmentioned clinical claims."""
    lines: list[str] = []
    for p in proposals:
        span_txt = str((p.get("original_span") or {}).get("text") or "").strip()
        eid = p["evidence_id"]
        em = evidence_questions.get(eid) or {}
        label = span_txt or str(em.get("question_en") or eid)
        ass = str(p.get("proposed_assertion", "PRESENT")).upper()
        val = p.get("proposed_value")
        attrs = p.get("clinical_attributes") or {}
        dur = attrs.get("duration")
        sev = attrs.get("severity")
        detail_parts = []
        if val is not None:
            vm = em.get("value_meaning") or {}
            meaning = vm.get(str(val))
            detail_parts.append(str(meaning.get("en") if isinstance(meaning, dict) else meaning) if meaning else str(val))
        if dur:
            detail_parts.append(f"duration: {dur}")
        if sev:
            detail_parts.append(f"severity: {sev}")
        suffix = f" ({', '.join(detail_parts)})" if detail_parts else ""
        if label.endswith("?"):
            lines.append(f"- Regarding \"{label}\" -> {ass}{suffix}.")
        elif ass == "PRESENT":
            lines.append(f"- You have {label}{suffix}.")
        elif ass == "ABSENT":
            lines.append(f"- You do NOT have {label}{suffix}.")
        else:
            lines.append(f"- {label} is currently {ass.lower()}{suffix}.")
    return lines
