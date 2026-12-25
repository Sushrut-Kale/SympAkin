"""Bounded Short-Term & Session-Level Conversation Memory (Section 15)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any


def update_conversation_memory(
    conv: dict[str, Any],
    turn_id: int,
    user_text: str,
    assistant_text: str,
    recognized_intents: list[str],
    extracted_entities: list[dict[str, Any]],
    pending_question: dict[str, Any] | None = None,
    active_clarification_id: str | None = None,
    max_recent_turns: int = 8,
    store_raw_text: bool = False,
) -> None:
    """Update bounded short-term memory & anchor concepts cleanly (no cross-session leakage)."""
    stm = conv.setdefault("short_term_memory", {})
    turns: list[dict[str, Any]] = list(stm.get("recent_turns") or [])

    # Privacy-preserving redacted summary unless session raw logging explicitly configured
    msg_sha = hashlib.sha256(user_text.encode("utf-8")).hexdigest()[:16]
    mentions = [
        {
            "mention": str(e.get("mention_text", "")),
            "canonical_name": e.get("canonical_name") or e.get("mention_text"),
            "canonical_id": e.get("canonical_id") or ((e.get("ontology_codes") or [None])[0]),
            "entity_type": e.get("entity_type") or ("SYMPTOM" if (e.get("backend_evidence_id") or e.get("normalized_evidence_id") or e.get("ontology_codes")) else None),
            "evidence_id": e.get("backend_evidence_id") or e.get("normalized_evidence_id"),
            "assertion": e.get("assertion") or ("ABSENT" if e.get("negation_flag") else ("UNCERTAIN" if e.get("uncertainty_flag") else e.get("presence_status"))),
            "attributes": e.get("attributes") or {},
        }
        for e in extracted_entities
    ]

    turn_rec: dict[str, Any] = {
        "turn_id": turn_id,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user_sha256": msg_sha,
        "user_char_len": len(user_text),
        "user_preview": user_text[:280] if store_raw_text else f"[redacted len={len(user_text)} sha={msg_sha}]",
        "assistant_message": assistant_text[:400],
        "recognized_intents": recognized_intents,
        "mentions": mentions,
        "question_evidence_id": pending_question.get("evidence_id") if pending_question else None,
    }
    turns.append(turn_rec)
    stm["recent_turns"] = turns[-max_recent_turns:]

    # Update active symptom anchor(s) for pronoun/anaphora resolution ("it", "that pain", "both")
    symptom_anchors = [
        {
            "mention": m["mention"],
            "canonical_name": m["canonical_name"] or m["mention"],
            "canonical_id": m["canonical_id"],
            "evidence_id": m["evidence_id"],
            "entity_type": m["entity_type"],
            "turn_id": turn_id,
        }
        for m in mentions
        if (m["entity_type"] in ("SYMPTOM", "CLINICAL_SIGN") or m["evidence_id"])
        and not m["mention"].strip().lower().startswith(("it ", "that ", "this "))
    ]
    if symptom_anchors:
        existing_anchors = list(stm.get("candidate_anchors") or [])
        # Keep latest distinct anchors capped at 6 inside short-term window
        merged: list[dict[str, Any]] = []
        seen: set[str] = set()
        for a in reversed(existing_anchors + symptom_anchors):
            key = str(a.get("evidence_id") or a.get("canonical_name") or a.get("mention")).lower()
            if key not in seen:
                seen.add(key)
                merged.append(a)
        merged.reverse()
        stm["candidate_anchors"] = merged[-6:]
        stm["active_symptom"] = symptom_anchors[-1] if len(symptom_anchors) == 1 else None
        stm["last_turn_anchors"] = symptom_anchors
    stm["active_clarification_id"] = active_clarification_id
    if pending_question:
        stm["last_assistant_question_text"] = pending_question.get("question_text")
