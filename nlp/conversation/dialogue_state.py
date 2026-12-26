"""Unified Dialogue State Tracking Backed Directly by AssessmentService (Single Source of Truth)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from nlp.conversation.schemas import DialogueState


def initialize_conversation_metadata(
    initial_state: DialogueState,
    goals: list[str] | None = None,
) -> dict[str, Any]:
    """Create initial dialogue tracking dictionary embedded cleanly into AssessmentService session payload."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "contract_version": "4.1.0",
        "dialogue_state": initial_state.value,
        "paused_from_state": None,
        "turn_number": 0,
        "state_history": [
            {"from_state": None, "to_state": initial_state.value, "trigger": "session_created", "turn_id": 0, "timestamp": now_iso}
        ],
        "rejected_observations": [],
        "superseded_observations": [],
        "unresolved_ambiguities": [],
        "clarification_attempts": {},
        "unsupported_concepts": [],
        "patient_corrections": [],
        "contradictions": [],
        "asked_questions": [],
        "skipped_questions": [],
        "conversation_goals": goals or ["gather_chief_complaint", "confirm_extracted_evidence", "clarify_ambiguities", "narrow_differential"],
        "short_term_memory": {
            "recent_turns": [],
            "active_symptom": None,
            "candidate_anchors": [],
            "active_clarification_id": None,
            "last_assistant_question_text": None,
        },
        "confirmed_attributes": {},
        "progress_guard": {
            "last_dialogue_state": initial_state.value,
            "last_pending_question_id": None,
            "last_pending_proposal_ids": [],
            "last_confirmed_revision": 0,
            "question_attempt_counts": {},
            "clarification_attempt_counts": {},
            "recently_rejected_concepts": [],
            "recently_skipped_questions": [],
            "uncertain_questions": [],
            "rejected_initial_batches": 0,
            "unsupported_turns": 0,
            "repeated_state_cycles": 0,
            "last_state_signature": None,
            "last_progress_event": "session_created",
            "last_progress_turn": 0,
            "recent_response_signatures": [],
        },
        "degraded_mode": False,
        "last_turn_response": None,
        "created_at": now_iso,
    }


def build_dialogue_state_view(
    sess_row: dict[str, Any],
    manifest: dict[str, Any],
    license_profile: str,
) -> dict[str, Any]:
    """Construct complete Section 10 DialogueState view without duplicating medical truth."""
    payload = sess_row["payload"]
    conv = payload.get("conversation") or initialize_conversation_metadata(DialogueState.AWAITING_INITIAL_COMPLAINT)
    pending_props = [
        p for p in (payload.get("pending_proposals") or [])
        if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")
    ]
    rejected_props = [
        p for p in (payload.get("pending_proposals") or [])
        if p.get("status") == "REJECTED"
    ]
    superseded_props = [
        p for p in (payload.get("pending_proposals") or [])
        if p.get("status") == "SUPERSEDED"
    ]
    pq = payload.get("pending_question")
    return {
        "session_id": sess_row["session_id"],
        "revision": sess_row["revision"],
        "turn_number": int(conv.get("turn_number", 0)),
        "dialogue_state": conv.get("dialogue_state", DialogueState.AWAITING_INITIAL_COMPLAINT.value),
        "current_pending_question": pq,
        "current_question_type": pq.get("data_type") if pq else None,
        "current_question_options": pq.get("possible_values", []) if pq else [],
        "confirmed_observations": payload.get("observed_answers", {}),
        "confirmed_attributes": conv.get("confirmed_attributes", {}),
        "pending_evidence_proposals": pending_props,
        "spatial_observations": list(payload.get("spatial_observations") or []),
        "unsupported_spatial_observations": [s for s in (payload.get("spatial_observations") or []) if s.get("confirmation_status") == "UNSUPPORTED"],
        "rejected_observations": rejected_props + list(conv.get("rejected_observations") or []),
        "superseded_observations": superseded_props + list(conv.get("superseded_observations") or []),
        "unresolved_ambiguities": list(conv.get("unresolved_ambiguities") or []),
        "pending_clarifications": list(payload.get("pending_clarifications") or []),
        "clarification_attempts": dict(conv.get("clarification_attempts") or {}),
        "unsupported_medical_concepts": list(conv.get("unsupported_concepts") or []),
        "patient_corrections": list(conv.get("patient_corrections") or []),
        "contradictions": list(conv.get("contradictions") or []),
        "previously_asked_questions": list(payload.get("question_history") or []),
        "skipped_questions": list(conv.get("skipped_questions") or []),
        "progress_guard": dict(conv.get("progress_guard") or {}),
        "conversation_goals": list(conv.get("conversation_goals") or []),
        "safety_status": payload.get("safety_screen", {}),
        "assessment_stopping_status": payload.get("stopping_reason"),
        "active_model_version": f"{manifest.get('model_id')}:{manifest.get('model_version')}",
        "license_profile": license_profile,
        "created_at": sess_row["created_at"],
        "updated_at": sess_row["updated_at"],
        "expires_at": sess_row["expires_at"],
    }
