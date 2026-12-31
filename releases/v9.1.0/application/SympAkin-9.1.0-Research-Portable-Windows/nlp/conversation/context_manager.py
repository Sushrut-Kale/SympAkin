"""Bounded Conversation Context Retrieval Window for NLP & Policy Calls."""

from __future__ import annotations

from typing import Any


def build_bounded_context(sess_row: dict[str, Any]) -> dict[str, Any]:
    """Assemble minimal active context (recent anchors, active question, pending proposals) without sending full transcript history."""
    payload = sess_row["payload"]
    conv = payload.get("conversation") or {}
    stm = conv.get("short_term_memory") or {}
    active_props = [
        p for p in (payload.get("pending_proposals") or [])
        if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")
    ]
    active_clars = list(payload.get("pending_clarifications") or [])
    return {
        "session_id": sess_row["session_id"],
        "revision": sess_row["revision"],
        "turn_number": int(conv.get("turn_number", 0)),
        "dialogue_state": conv.get("dialogue_state", "AWAITING_INITIAL_COMPLAINT"),
        "active_question": payload.get("pending_question"),
        "active_clarification": active_clars[0] if active_clars else None,
        "pending_clarifications": active_clars,
        "pending_proposals": active_props,
        "active_symptom": stm.get("active_symptom"),
        "candidate_anchors": list(stm.get("candidate_anchors") or []),
        "last_turn_anchors": list(stm.get("last_turn_anchors") or []),
        "confirmed_observations": dict(payload.get("observed_answers") or {}),
        "confirmed_attributes": dict(conv.get("confirmed_attributes") or {}),
        "clarification_attempts": dict(conv.get("clarification_attempts") or {}),
        "skipped_questions": list(conv.get("skipped_questions") or []),
        "safety_escalation_active": bool((payload.get("safety_screen") or {}).get("escalation_required")),
    }
