"""Core Offline Conversation Engine Unifying V4.1 Dialogue State with V3.1/V4.0-E-R AssessmentService."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from backend.app.core.exceptions import (
    IdempotencyConflictError,
    InvalidStateTransitionError,
    OptimisticConcurrencyError,
    SafetySubsystemUnavailableError,
    ValidationInputError,
)
from backend.app.inference.math_engine import apply_temperature_scaling_log_probs, shannon_entropy_bits
from backend.app.questioning.eig_policy import evaluate_stopping_criteria
from backend.app.safety.screener import SafetySubsystemError
from backend.app.schemas.assessment import AssessmentState
from backend.app.services.assessment_service import RESEARCH_DISCLAIMER, AssessmentService
from nlp.conversation.answer_interpreter import interpret_contextual_answer
from nlp.conversation.clarification_manager import select_next_clarification
from nlp.conversation.confirmation_manager import build_confirmation_batch_from_turn
from nlp.conversation.context_manager import build_bounded_context
from nlp.conversation.contradiction_resolver import detect_contradictions
from nlp.conversation.conversation_memory import update_conversation_memory
from nlp.conversation.conversation_safety import IGNORE_SAFETY_INJECTION_RE, screen_conversation_turn
from nlp.conversation.correction_handler import analyze_correction
from nlp.conversation.dialogue_policy import decide_next_dialogue_state
from nlp.conversation.dialogue_state import build_dialogue_state_view, initialize_conversation_metadata
from nlp.conversation.exceptions import ConversationValidationError, IllegalDialogueTransitionError
from nlp.conversation.intent_classifier import (
    CONFIRM_ALL_RE,
    CONFIRM_SIMPLE_RE,
    EXPLAIN_DX_RE,
    GREETING_RE,
    MEANING_Q_RE,
    PAUSE_RE,
    REPEAT_RE,
    RESUME_RE,
    SKIP_RE,
    STOP_RE,
    SUMMARY_RE,
    UNCERTAIN_RE,
    UNKNOWN_ANS_RE,
    WHY_Q_RE,
    classify_patient_intents,
)
from nlp.conversation.intent_router import route_intents
from nlp.conversation.question_orchestrator import format_controlled_question, orchestrate_next_eig_question
from nlp.conversation.reference_resolver import resolve_references
from nlp.conversation.response_generator import build_structured_summary_payload, generate_grounded_response
from nlp.conversation.schemas import (
    TERMINAL_DIALOGUE_STATES,
    ConversationResponse,
    DialogueState,
    PatientIntent,
    ResponseType,
)
from nlp.conversation.state_machine import DialogueStateMachine

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()


def _load_conv_config() -> dict[str, Any]:
    cfg_p = ROOT / "nlp" / "configs" / "v4_1_conversation_config.yaml"
    if cfg_p.is_file():
        return yaml.safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    return {
        "max_recent_turns": 8,
        "max_clarification_attempts_per_concept": 2,
        "proposal_ttl_seconds": 900,
        "log_raw_patient_text": False,
        "intent_abstain_threshold": 0.45,
    }


def _is_pure_control_command(text: str, dialogue_state: DialogueState, has_pending_props: bool) -> bool:
    """Fast-path pure non-clinical commands & confirm-all replies without heavy transformer RPC calls."""
    low = text.strip().lower()
    if not low:
        return True
    if any(pat.search(low) for pat in (PAUSE_RE, RESUME_RE, STOP_RE, REPEAT_RE, SUMMARY_RE, WHY_Q_RE, EXPLAIN_DX_RE)):
        if len(low.split()) <= 10:
            return True
    if GREETING_RE.match(low) or SKIP_RE.fullmatch(low):
        return True
    if CONFIRM_ALL_RE.fullmatch(low) or re.fullmatch(r"\s*(?:reject all|no,?\s*reject all|cancel)\s*[.!]?\s*", low):
        if has_pending_props and dialogue_state in (DialogueState.AWAITING_EVIDENCE_CONFIRMATION, DialogueState.AWAITING_CLARIFICATION):
            return True
        if not has_pending_props:
            return True
    if dialogue_state == DialogueState.AWAITING_EVIDENCE_CONFIRMATION and has_pending_props:
        if CONFIRM_SIMPLE_RE.fullmatch(low):
            return True
    return False


def _allowed_actions_for_state(state: DialogueState, has_proposals: bool, has_question: bool, has_clar: bool) -> list[str]:
    if state in TERMINAL_DIALOGUE_STATES:
        return ["VIEW_SUMMARY", "DELETE_SESSION"] if state != DialogueState.ESCALATION_REQUIRED else ["SEEK_EMERGENCY_CARE", "DELETE_SESSION"]
    if state == DialogueState.ASSESSMENT_PAUSED:
        return ["RESUME", "STOP", "DELETE_SESSION"]
    actions = ["SEND_MESSAGE", "PAUSE", "FINISH", "REQUEST_SUMMARY"]
    if has_proposals:
        actions.extend(["CONFIRM_ALL", "CONFIRM_SELECTED", "REJECT_SELECTED", "REJECT_ALL", "CORRECT_PROPOSAL"])
    if has_clar:
        actions.append("ANSWER_CLARIFICATION")
    if has_question and not has_proposals:
        actions.extend(["ANSWER_QUESTION", "SKIP_QUESTION", "ASK_WHY"])
    return list(dict.fromkeys(actions))


class ConversationEngine:
    """Stateful V4.1 Conversational Dialogue Engine backed atomically by AssessmentService SQLite WAL."""

    def __init__(self, assessment_service: AssessmentService, config: dict[str, Any] | None = None) -> None:
        self.svc = assessment_service
        self.cfg = config or _load_conv_config()

    def status(self) -> dict[str, Any]:
        nlp_st = self.svc.get_nlp_status()
        return {
            "conversation_engine_version": "4.1.0",
            "contract_version": "4.1.0",
            "confirmation_policy": "POLICY_C_CONFIRMATION_FIRST",
            "local_generative_model_enabled": bool(self.cfg.get("enable_local_generative_model", False)),
            "offline_only": True,
            "nlp_status": nlp_st,
        }

    def start_conversation(
        self,
        age: float | None = None,
        sex: str | None = None,
        initial_message: str | None = None,
        max_questions: int | None = None,
        include_kg_context: bool = True,
        research_mode: str = "LEGACY_BAYESIAN",
        license_profile: str = "unrestricted",
        explicit_setting: str | None = None,
    ) -> dict[str, Any]:
        from backend.app.reasoning.license_guard import validate_session_license
        from backend.app.reasoning.schemas import ResearchMode
        rm = ResearchMode(str(getattr(research_mode, "value", research_mode)))
        lic = validate_session_license(license_profile)
        try:
            self.svc.safety.verify_available()
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        max_q = max_questions or self.svc.settings.default_max_questions
        lp = self.svc._initial_log_posterior(age, sex, {})
        probs = apply_temperature_scaling_log_probs(lp, self.svc.temperature)
        safety_init = screen_conversation_turn(self.svc.safety, [], {}, {}, posterior_probs=probs)

        init_dstate = DialogueState.AWAITING_INITIAL_COMPLAINT
        conv_meta = initialize_conversation_metadata(init_dstate)
        payload = {
            "age": age,
            "sex": sex,
            "chief_complaint": "",
            "free_texts": [],
            "include_kg_context": include_kg_context,
            "max_questions": max_q,
            "confirmation_policy": "POLICY_C_CONFIRMATION_FIRST",
            "mapped_initial_evidence": [],
            "observed_answers": {},
            "pending_proposals": [],
            "proposal_audit_log": [],
            "log_posterior": lp.tolist(),
            "questions_asked": 0,
            "pending_question": None,
            "question_history": [],
            "stopping_reason": None,
            "abstained": False,
            "safety_screen": safety_init,
            "pending_clarifications": [],
            "asked_clarification_keys": [],
            "conversation": conv_meta,
            "research_mode": rm.value,
            "license_profile": lic,
            "explicit_setting": explicit_setting,
        }

        sid, tok, meta = self.svc.sessions.create_session(
            model_version=f"{self.svc.manifest['model_id']}:{self.svc.manifest['model_version']}",
            dataset_version=self.svc.manifest["training_dataset_version"],
            state=AssessmentState.QUESTION_PENDING.value,
            payload=payload,
        )

        if initial_message and initial_message.strip():
            try:
                resp = self.process_message(sid, tok, initial_message.strip())
            except Exception:
                # The caller has no token until start succeeds.
                self.svc.sessions.delete_session(sid, tok)
                raise
            resp["session_token"] = tok
            return resp

        msg, speech, pres = generate_grounded_response(
            dialogue_state=init_dstate,
            response_type=ResponseType.GREETING,
            pending_proposals=[],
            pending_question=None,
            clarification_req=None,
            unsupported_concepts=[],
            evidence_questions=self.svc.evidence_questions,
            safety_screen=safety_init,
        )
        out = ConversationResponse(
            session_id=sid,
            session_token=tok,
            revision=meta["revision"],
            turn_id=0,
            dialogue_state=init_dstate,
            recognized_intents=[PatientIntent.GREETING],
            assistant_message=msg,
            speech_friendly_text=speech,
            response_type=ResponseType.GREETING,
            pending_question=None,
            pending_proposals=[],
            clarification_request=None,
            confirmed_evidence_count=0,
            unsupported_observations=[],
            safety_status=safety_init,
            assessment_status=AssessmentState.QUESTION_PENDING.value,
            allowed_actions=_allowed_actions_for_state(init_dstate, False, False, False),
            requires_confirmation=False,
            degraded_mode=False,
            model_versions={"conversation_engine": "4.1.0", "bayesian_model": f"{self.svc.manifest['model_id']}:{self.svc.manifest['model_version']}"},
            research_disclaimer=RESEARCH_DISCLAIMER,
            presentation_metadata=pres,
        )
        return out.model_dump(mode="json")

    def process_message(
        self,
        session_id: str,
        session_token: str,
        message: str,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
        proposal_actions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if not message or not isinstance(message, str) or not message.strip():
            raise ConversationValidationError("Message must not be empty.")
        max_chars = int(self.cfg.get("max_message_chars", 4096))
        if len(message) > max_chars:
            raise ConversationValidationError(f"Message exceeds maximum {max_chars} characters.")

        sess = self.svc.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(
            json.dumps({"message": message, "proposal_actions": proposal_actions or []}, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        if idempotency_key:
            cached = self.svc.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached

        if expected_revision is not None and expected_revision != sess["revision"]:
            raise OptimisticConcurrencyError(expected_revision)

        payload = json.loads(json.dumps(sess["payload"]))
        conv = payload.setdefault("conversation", initialize_conversation_metadata(DialogueState.AWAITING_INITIAL_COMPLAINT))
        cur_dstate = DialogueState(conv.get("dialogue_state", DialogueState.AWAITING_INITIAL_COMPLAINT.value))
        if DialogueStateMachine.is_terminal(cur_dstate):
            raise IllegalDialogueTransitionError(cur_dstate.value, DialogueState.EXTRACTING_OBSERVATIONS.value, "Session is already in terminal state")

        props = list(payload.get("pending_proposals") or [])
        self.svc._expire_stale_proposals(props)
        active_props = [p for p in props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        if proposal_actions and not active_props:
            # Verify whether user passed invalid or expired proposal_ids
            pass

        turn_id = int(conv.get("turn_number", 0)) + 1
        conv["turn_number"] = turn_id
        if not payload.get("chief_complaint") and cur_dstate == DialogueState.AWAITING_INITIAL_COMPLAINT:
            payload["chief_complaint"] = message.strip()[:300]
        payload.setdefault("free_texts", []).append(message.strip())

        ctx = build_bounded_context({**sess, "payload": payload})
        active_q = ctx["active_question"]
        pending_clars = list(ctx["pending_clarifications"])

        # Fast-path control/confirmation commands vs full Hybrid NLP analysis
        pure_cmd = _is_pure_control_command(message, cur_dstate, bool(active_props)) and not proposal_actions
        if pure_cmd:
            nlp_out: dict[str, Any] = {
                "runtime_state": "FAST_COMMAND_PATH",
                "extracted_entities": [],
                "accepted_evidence": [],
                "clarification_requests": [],
                "unsupported_concepts": [],
                "answer_parse": None,
                "safety_screen": {"escalation_required": False, "triggered_rules": []},
                "model_versions": {"conversation_engine": "4.1.0"},
                "degraded_reasons": [],
            }
        else:
            asked_keys = set(payload.get("asked_clarification_keys") or [])
            nlp_out = self.svc.nlp_pipeline.analyze(message, active_question=active_q, asked_clarifications=asked_keys)

        degraded = bool(nlp_out.get("degraded_reasons")) or nlp_out.get("runtime_state") == "DEGRADED"
        conv["degraded_mode"] = degraded

        # 1. Immediate Safety Screen BEFORE any confirmation or intent override!
        proposed_safety_map = {
            u["evidence_id"]: {"presence_status": u["presence_status"], "value": u.get("value")}
            for u in (nlp_out.get("accepted_evidence") or [])
        }
        already_esc = bool((payload.get("safety_screen") or {}).get("escalation_required"))
        lp_cur = np.asarray(payload["log_posterior"], dtype=np.float64)
        probs_cur = apply_temperature_scaling_log_probs(lp_cur, self.svc.temperature)
        safety_res = screen_conversation_turn(
            safety_screener=self.svc.safety,
            free_texts=payload["free_texts"],
            observed_answers=payload["observed_answers"],
            proposed_answers=proposed_safety_map,
            nlp_safety=nlp_out.get("safety_screen"),
            posterior_probs=probs_cur,
            already_escalated=already_esc,
        )

        # 2. Intent Recognition & Deterministic Routing
        intent_res = classify_patient_intents(
            message=message,
            dialogue_state=cur_dstate,
            active_question=active_q,
            pending_proposals=active_props,
            pending_clarifications=pending_clars,
            nlp_out=nlp_out,
            explicit_proposal_actions=proposal_actions,
            intent_abstain_threshold=float(self.cfg.get("intent_abstain_threshold", 0.45)),
        )
        plan = route_intents(intent_res, has_active_question=bool(active_q))

        # Safety interruption overrides every conversational state (even PAUSED / AWAITING_CONFIRMATION)
        if safety_res.get("escalation_required") or plan.has_safety_priority:
            DialogueStateMachine.apply_transition(conv, DialogueState.ESCALATION_REQUIRED, "safety_escalation", turn_id)
            payload["safety_screen"] = safety_res
            payload["stopping_reason"] = "EMERGENCY_ESCALATION_TRIGGERED"
            payload["pending_proposals"] = props
            payload["pending_question"] = None
            msg, speech, pres = generate_grounded_response(
                DialogueState.ESCALATION_REQUIRED, ResponseType.SAFETY_ESCALATION,
                active_props, None, None, [], self.svc.evidence_questions, safety_res,
            )
            return self._commit_turn(
                session_id, sess, payload, conv, AssessmentState.ESCALATION_REQUIRED.value,
                DialogueState.ESCALATION_REQUIRED, intent_res.priority_ordered_intents,
                msg, speech, ResponseType.SAFETY_ESCALATION, None, active_props, None,
                [], safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
            )

        # 3. Reference Resolution & Contextual Interpretation
        refs = resolve_references(message, ctx)
        ambiguous_refs = [r for r in refs if r.ambiguous]

        # Track unsupported medical concepts & historical mentions transparently
        new_unsupported = list(nlp_out.get("unsupported_concepts") or [])
        if new_unsupported:
            existing_unsup = list(conv.get("unsupported_concepts") or [])
            seen_u = {str(u.get("mention_text", "")).lower() for u in existing_unsup}
            for u in new_unsupported:
                if str(u.get("mention_text", "")).lower() not in seen_u:
                    existing_unsup.append(u)
                    seen_u.add(str(u.get("mention_text", "")).lower())
            conv["unsupported_concepts"] = existing_unsup

        for ent in nlp_out.get("extracted_entities") or []:
            if ent.get("temporality") == "HISTORICAL" or ent.get("experiencer") != "PATIENT":
                conv.setdefault("historical_mentions", []).append({
                    "mention": ent.get("mention_text"),
                    "assertion": ent.get("assertion"),
                    "temporality": ent.get("temporality"),
                    "experiencer": ent.get("experiencer"),
                    "turn_id": turn_id,
                })

        observed = payload["observed_answers"]
        audit_log = list(payload.get("proposal_audit_log") or [])
        custom_note: str | None = None
        resp_type = ResponseType.INITIAL_COMPLAINT_REQUEST
        target_dstate = cur_dstate
        assessment_state_str = sess["state"]
        chosen_clar: dict[str, Any] | None = None
        contradictions: list[dict[str, Any]] = []
        evidence_confirmed_this_turn = False
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Handle terminal/pause/resume control commands first
        if "TERMINATE_SESSION" in plan.steps:
            DialogueStateMachine.apply_transition(conv, DialogueState.SESSION_TERMINATED, "patient_requested_stop", turn_id)
            payload["stopping_reason"] = "PATIENT_REQUESTED_STOP"
            payload["pending_question"] = None
            msg, speech, pres = generate_grounded_response(
                DialogueState.SESSION_TERMINATED, ResponseType.SESSION_COMPLETION,
                active_props, None, None, conv.get("unsupported_concepts", []),
                self.svc.evidence_questions, safety_res, custom_note="Session stopped at your request.",
            )
            return self._commit_turn(
                session_id, sess, payload, conv, AssessmentState.ASSESSMENT_COMPLETE.value,
                DialogueState.SESSION_TERMINATED, intent_res.priority_ordered_intents,
                msg, speech, ResponseType.SESSION_COMPLETION, None, active_props, None,
                new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
            )

        if "PAUSE_SESSION" in plan.steps:
            conv["paused_from_state"] = cur_dstate.value
            DialogueStateMachine.apply_transition(conv, DialogueState.ASSESSMENT_PAUSED, "patient_requested_pause", turn_id)
            msg, speech, pres = generate_grounded_response(
                DialogueState.ASSESSMENT_PAUSED, ResponseType.PAUSE,
                active_props, active_q, None, [], self.svc.evidence_questions, safety_res,
            )
            return self._commit_turn(
                session_id, sess, payload, conv, sess["state"],
                DialogueState.ASSESSMENT_PAUSED, intent_res.priority_ordered_intents,
                msg, speech, ResponseType.PAUSE, active_q, active_props, None,
                new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
            )

        if cur_dstate == DialogueState.ASSESSMENT_PAUSED:
            if "RESUME_SESSION" in plan.steps:
                resume_to = DialogueState(conv.get("paused_from_state") or DialogueState.AWAITING_INITIAL_COMPLAINT.value)
                conv["paused_from_state"] = None
                DialogueStateMachine.apply_transition(conv, resume_to, "patient_requested_resume", turn_id)
                cur_dstate = resume_to
                if len(plan.steps) == 1:
                    rtype = ResponseType.EVIDENCE_CONFIRMATION if active_props else (ResponseType.MEDICAL_QUESTION if active_q else ResponseType.RESUME)
                    msg, speech, pres = generate_grounded_response(
                        resume_to, rtype, active_props, active_q, None, [], self.svc.evidence_questions, safety_res,
                        custom_note="Welcome back. Resuming your assessment.",
                    )
                    return self._commit_turn(
                        session_id, sess, payload, conv, sess["state"],
                        resume_to, intent_res.priority_ordered_intents,
                        msg, speech, rtype, active_q, active_props, None,
                        new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
                    )
            else:
                msg, speech, pres = generate_grounded_response(
                    DialogueState.ASSESSMENT_PAUSED, ResponseType.PAUSE,
                    active_props, active_q, None, [], self.svc.evidence_questions, safety_res,
                    custom_note="Your assessment is currently paused. Say 'resume' to continue or 'stop' to finish.",
                )
                return self._commit_turn(
                    session_id, sess, payload, conv, sess["state"],
                    DialogueState.ASSESSMENT_PAUSED, intent_res.priority_ordered_intents,
                    msg, speech, ResponseType.PAUSE, active_q, active_props, None,
                    new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
                )

        # Conflict intent guard ("Yes and no")
        if plan.has_conflict:
            chosen_clar = {
                "clarification_id": f"clar_turn_{turn_id}",
                "category": "AMBIGUOUS_ASSERTION",
                "trigger_text": message[:60],
                "prompt": plan.conflict_prompt,
                "options": [{"label": "Yes"}, {"label": "No"}, {"label": "Not sure"}],
            }
            DialogueStateMachine.apply_transition(conv, DialogueState.AWAITING_CLARIFICATION, "conflicting_intents", turn_id)
            msg, speech, pres = generate_grounded_response(
                DialogueState.AWAITING_CLARIFICATION, ResponseType.CLARIFICATION,
                active_props, active_q, chosen_clar, new_unsupported, self.svc.evidence_questions, safety_res,
            )
            return self._commit_turn(
                session_id, sess, payload, conv, sess["state"],
                DialogueState.AWAITING_CLARIFICATION, intent_res.priority_ordered_intents,
                msg, speech, ResponseType.CLARIFICATION, active_q, active_props, chosen_clar,
                new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
            )

        # Handle patient interruptions (Summary / Repeat / Why / Meaning / Remaining budget) cleanly
        if "HANDLE_PATIENT_INTERRUPTION" in plan.steps:
            custom_note = self._build_interruption_note(message, intent_res.priority_ordered_intents, {**sess, "payload": payload})
            if len(plan.steps) == 1:
                rtype = (
                    ResponseType.ASSESSMENT_SUMMARY if PatientIntent.REQUEST_SUMMARY in intent_res.priority_ordered_intents
                    else ResponseType.QUESTION_EXPLANATION
                )
                # Keep exact current dialogue state while answering interruption
                stay_state = cur_dstate
                msg, speech, pres = generate_grounded_response(
                    stay_state, rtype, active_props, active_q, pending_clars[0] if pending_clars else None,
                    new_unsupported, self.svc.evidence_questions, safety_res, custom_note=custom_note,
                )
                return self._commit_turn(
                    session_id, sess, payload, conv, sess["state"],
                    stay_state, intent_res.priority_ordered_intents,
                    msg, speech, rtype, active_q, active_props, pending_clars[0] if pending_clars else None,
                    new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
                )

        # Guard: pure confirm/reject-all when no proposals are active -> inform cleanly without running NER on "all"
        if pure_cmd and not active_props and not proposal_actions and CONFIRM_ALL_RE.fullmatch(message.strip().lower()):
            msg, speech, pres = generate_grounded_response(
                cur_dstate, resp_type if active_q is None else ResponseType.MEDICAL_QUESTION,
                active_props, active_q, pending_clars[0] if pending_clars else None,
                new_unsupported, self.svc.evidence_questions, safety_res,
                custom_note="There are no pending symptom observations waiting for confirmation right now.",
            )
            return self._commit_turn(
                session_id, sess, payload, conv, sess["state"],
                cur_dstate, intent_res.priority_ordered_intents,
                msg, speech, resp_type if active_q is None else ResponseType.MEDICAL_QUESTION,
                active_q, active_props, pending_clars[0] if pending_clars else None,
                new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
            )

        # Process proposal confirmation / rejection / explicit actions (enforcing immutable server proposal & HMAC)
        all_initial_rejected_this_turn = False
        if "PROCESS_PROPOSAL_DECISION" in plan.steps or proposal_actions:
            DialogueStateMachine.apply_transition(conv, DialogueState.UPDATING_CONFIRMED_EVIDENCE, "process_proposal_decision", turn_id)
            batch_dec = build_confirmation_batch_from_turn(message, intent_res.priority_ordered_intents, active_props, proposal_actions)
            if batch_dec["cancelled"]:
                custom_note = "Okay, I have paused confirmation for those pending observations."
                DialogueStateMachine.apply_transition(conv, DialogueState.AWAITING_EVIDENCE_CONFIRMATION, "confirmation_cancelled", turn_id)
                msg, speech, pres = generate_grounded_response(
                    DialogueState.AWAITING_EVIDENCE_CONFIRMATION, ResponseType.EVIDENCE_CONFIRMATION,
                    active_props, active_q, None, new_unsupported, self.svc.evidence_questions, safety_res, custom_note=custom_note,
                )
                return self._commit_turn(
                    session_id, sess, payload, conv, sess["state"],
                    DialogueState.AWAITING_EVIDENCE_CONFIRMATION, intent_res.priority_ordered_intents,
                    msg, speech, ResponseType.EVIDENCE_CONFIRMATION, active_q, active_props, None,
                    new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
                )

            prop_by_id = {p["proposal_id"]: p for p in props}
            pg = conv.setdefault("progress_guard", {})
            for idx_item, item in enumerate(batch_dec["items"], 1):
                act = str(item.get("action") or "").upper()
                if act not in ("CONFIRM", "REJECT", "CORRECT"):
                    raise ValidationInputError(f"Invalid proposal action '{item.get('action')}'.")
                if act == "CONFIRM":
                    forbidden = set(item.keys()) - {"proposal_id", "action"}
                    if forbidden:
                        raise ValidationInputError(f"CONFIRM forbids immutable override fields: {sorted(forbidden)}.")
                    pid = str(item.get("proposal_id") or "")
                    if pid not in prop_by_id:
                        raise ValidationInputError(f"Unknown proposal_id '{pid}'.")
                    mp = prop_by_id[pid]
                    self.svc._verify_server_proposal(mp, session_id, now_iso)
                    eid = str(mp["evidence_id"]).strip()
                    pst = str(mp["proposed_assertion"]).upper()
                    val = mp.get("proposed_value")
                    self.svc._validate_ddxplus_observation(eid, pst, val)
                    is_corr = bool(mp.get("is_correction_proposal", False))
                    mp["status"] = "CONFIRMED"
                    observed[eid] = {"presence_status": pst, "value": val}
                    if mp.get("clinical_attributes"):
                        conv.setdefault("confirmed_attributes", {})[eid] = mp["clinical_attributes"]
                    audit_log.append({"proposal_id": pid, "evidence_id": eid, "action": "CONFIRM", "final_assertion": pst, "is_correction_confirmed": is_corr, "timestamp": now_iso})
                    pg["last_confirmed_revision"] = sess["revision"] + 1
                    pg["last_progress_event"] = f"confirmed:{eid}"
                    pg["last_progress_turn"] = turn_id
                    evidence_confirmed_this_turn = True
                    if active_q and eid == active_q.get("evidence_id"):
                        payload["questions_asked"] = int(payload.get("questions_asked", 0)) + 1
                        payload["pending_question"] = None
                        active_q = None
                elif act == "REJECT":
                    forbidden = set(item.keys()) - {"proposal_id", "action", "reason"}
                    if forbidden:
                        raise ValidationInputError(f"REJECT forbids unexpected fields: {sorted(forbidden)}.")
                    pid = str(item.get("proposal_id") or "")
                    if pid not in prop_by_id:
                        raise ValidationInputError(f"Unknown proposal_id '{pid}'.")
                    mp = prop_by_id[pid]
                    self.svc._verify_server_proposal(mp, session_id, now_iso)
                    eid = str(mp["evidence_id"]).strip()
                    mp["status"] = "REJECTED"
                    conv.setdefault("rejected_observations", []).append({"evidence_id": eid, "proposal_id": pid, "turn_id": turn_id})
                    pg.setdefault("recently_rejected_concepts", []).append(eid)
                    pg["last_progress_event"] = f"rejected:{eid}"
                    pg["last_progress_turn"] = turn_id
                    audit_log.append({"proposal_id": pid, "evidence_id": eid, "action": "REJECT", "timestamp": now_iso})
                else:  # act == "CORRECT" -> stage NEW server-owned corrected proposal requiring explicit confirmation
                    forbidden = set(item.keys()) - {"proposal_id", "evidence_id", "action", "presence_status", "value", "reason"}
                    if forbidden:
                        raise ValidationInputError(f"CORRECT forbids unexpected fields: {sorted(forbidden)}.")
                    pid = item.get("proposal_id")
                    eid_req = str(item.get("evidence_id") or "").strip() or None
                    pst_new = str(item.get("presence_status") or "").upper()
                    val_new = item.get("value")
                    if not pst_new:
                        raise ValidationInputError("CORRECT requires presence_status.")
                    sup_pid = None
                    if pid:
                        if pid not in prop_by_id:
                            raise ValidationInputError(f"Unknown proposal_id '{pid}'.")
                        mp = prop_by_id[pid]
                        self.svc._verify_server_proposal(mp, session_id, now_iso)
                        if eid_req and eid_req != mp["evidence_id"]:
                            raise ValidationInputError(f"CORRECT evidence_id mismatch on '{pid}'.")
                        eid = str(mp["evidence_id"]).strip()
                        mp["status"] = "SUPERSEDED_BY_CORRECTION"
                        sup_pid = str(pid)
                    elif eid_req and (eid_req in observed or any(p.get("evidence_id") == eid_req for p in props)):
                        eid = eid_req
                    else:
                        raise ValidationInputError("CORRECT requires proposal_id or existing evidence_id.")
                    self.svc._validate_ddxplus_observation(eid, pst_new, val_new)
                    from datetime import timedelta as _td
                    import secrets as _secrets
                    corr_exp_iso = (datetime.now(timezone.utc) + _td(seconds=int(self.cfg.get("proposal_ttl_seconds", 900)))).strftime("%Y-%m-%dT%H:%M:%SZ")
                    new_pid = f"prop_r{sess['revision'] + 1}_{eid}_corr{idx_item}_{_secrets.token_hex(6)}"
                    corr_prop = self.svc._finalize_server_proposal({
                        "proposal_id": new_pid,
                        "session_id": session_id,
                        "assessment_id": session_id,
                        "conversation_id": session_id,
                        "session_revision": sess["revision"] + 1,
                        "proposal_version": "5.0-e-r",
                        "canonical_concept_id": eid,
                        "evidence_id": eid,
                        "original_span": {"text": item.get("reason") or f"User correction for {eid}", "start": 0, "end": 0},
                        "source_observation_ref": {"supersedes_proposal_id": sup_pid, "supersedes_evidence_id": eid},
                        "proposed_assertion": pst_new,
                        "proposed_value": val_new,
                        "clinical_attributes": {"temporality": "CURRENT", "experiencer": "PATIENT", "is_correction_proposal": True},
                        "confidence": {"overall": 1.0},
                        "mapping_confidence": 1.0,
                        "model_version": {},
                        "provenance": {"source_dataset": "user_correction_staged", "extraction_method": "explicit_correction_workflow", "license_tier": payload.get("license_profile", "unrestricted")},
                        "ambiguity_status": "NONE",
                        "validation_status": "VALIDATED_PENDING_CONFIRMATION",
                        "status": "AWAITING_CONFIRMATION",
                        "is_correction_proposal": True,
                        "supersedes_proposal_id": sup_pid,
                        "supersedes_evidence_id": eid,
                        "created_at": now_iso,
                        "expires_at": corr_exp_iso,
                    })
                    props.append(corr_prop)
                    conv.setdefault("patient_corrections", []).append({"evidence_id": eid, "to": pst_new, "turn_id": turn_id, "confirmed": False, "staged_proposal_id": new_pid})
                    audit_log.append({"proposal_id": new_pid, "supersedes_proposal_id": sup_pid, "evidence_id": eid, "action": "CORRECT_PROPOSED", "final_assertion": pst_new, "timestamp": now_iso})
                    pg["last_progress_event"] = f"correction_staged:{eid}"
                    pg["last_progress_turn"] = turn_id

            if not observed and not [p for p in props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")] and batch_dec["items"] and all(str(x.get("action", "")).upper() == "REJECT" for x in batch_dec["items"]):
                all_initial_rejected_this_turn = True
            cur_dstate = DialogueState.UPDATING_CONFIRMED_EVIDENCE

        # Process corrections (to pending proposals or confirmed evidence -> always staged cleanly for confirmation!)
        corr_info: dict[str, Any] = {"correction_kind": "NO_CORRECTION"}
        if "PROCESS_CORRECTION" in plan.steps and not proposal_actions:
            DialogueStateMachine.apply_transition(conv, DialogueState.PROCESSING_CORRECTION, "patient_correction", turn_id)
            cur_dstate = DialogueState.PROCESSING_CORRECTION
            corr_info = analyze_correction(message, ctx, nlp_out, refs)
            for cu in corr_info.get("pending_proposal_updates") or []:
                for p in props:
                    if p["proposal_id"] == cu["proposal_id"] and p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED"):
                        if cu["action"] == "REJECT":
                            p["status"] = "REJECTED"
                            audit_log.append({"proposal_id": p["proposal_id"], "evidence_id": p["evidence_id"], "action": "REJECT_BY_CORRECTION", "timestamp": now_iso})
                        elif cu["action"] == "CORRECT":
                            # The extraction step issues a new immutable proposal for
                            # this evidence. Keep the original intact until then.
                            conv.setdefault("patient_corrections", []).append({"evidence_id": p["evidence_id"], "corrected_to": cu["presence_status"], "turn_id": turn_id, "confirmed": False})
            if corr_info.get("updated_attributes") and corr_info.get("attribute_target"):
                custom_note = f"Noted updated details ({corr_info['updated_attributes']}) for '{corr_info['attribute_target']}'; please confirm below."

        # Process clarification responses cleanly
        if "PROCESS_CLARIFICATION" in plan.steps and pending_clars:
            c0 = pending_clars.pop(0)
            asked_list = list(payload.get("asked_clarification_keys") or [])
            asked_list.append(f"{c0.get('reason','')}:{str(c0.get('trigger_text','')).lower()}")
            payload["asked_clarification_keys"] = list(dict.fromkeys(asked_list))

        # Process SKIP_ACTIVE_QUESTION without marking ABSENT
        # Process SKIP / UNKNOWN / UNCERTAIN answers on active_q cleanly WITHOUT converting to ABSENT or repeating endlessly!
        pg = conv.setdefault("progress_guard", {})
        if active_q and ("SKIP_ACTIVE_QUESTION" in plan.steps or PatientIntent.ANSWER_UNCERTAIN in intent_res.priority_ordered_intents):
            seid = active_q["evidence_id"]
            low_msg = message.strip().lower()
            is_true_unknown = bool(UNKNOWN_ANS_RE.search(low_msg) or "SKIP_ACTIVE_QUESTION" in plan.steps)
            if is_true_unknown:
                observed[seid] = {"presence_status": "UNKNOWN", "value": None}
                if seid not in conv.setdefault("skipped_questions", []):
                    conv["skipped_questions"].append(seid)
                if seid not in pg.setdefault("recently_skipped_questions", []):
                    pg["recently_skipped_questions"].append(seid)
                pg["last_progress_event"] = f"unknown_or_skipped:{seid}"
                pg["last_progress_turn"] = turn_id
                payload["pending_question"] = None
                active_q = None
                evidence_confirmed_this_turn = True
                custom_note = (
                    "I have recorded that as unknown and will move on to another question."
                    if UNKNOWN_ANS_RE.search(low_msg)
                    else "Okay, we will skip that question and mark it as unknown."
                )
            elif not (nlp_out.get("extracted_entities") or []):
                observed[seid] = {"presence_status": "UNCERTAIN", "value": None}
                if seid not in conv.setdefault("skipped_questions", []):
                    conv["skipped_questions"].append(seid)
                if seid not in pg.setdefault("uncertain_questions", []):
                    pg["uncertain_questions"].append(seid)
                pg["last_progress_event"] = f"uncertain:{seid}"
                pg["last_progress_turn"] = turn_id
                payload["pending_question"] = None
                active_q = None
                evidence_confirmed_this_turn = True
                custom_note = "Got it — I have noted your answer as uncertain and moved to the next question."

        # Extract medical NLP answers & additional symptoms -> stage strictly as AWAITING_CONFIRMATION proposals!
        newly_staged_props: list[dict[str, Any]] = []
        if ("INTERPRET_CONTEXTUAL_ANSWER" in plan.steps or "EXTRACT_AND_PROPOSE_OBSERVATIONS" in plan.steps or corr_info["correction_kind"] in ("PENDING_PROPOSAL_CORRECTION", "CONFIRMED_EVIDENCE_CORRECTION", "TEMPORAL_EVOLUTION_UPDATE", "NEW_CORRECTION_PROPOSAL")) and not pure_cmd and not evidence_confirmed_this_turn:
            if cur_dstate not in (DialogueState.EXTRACTING_OBSERVATIONS, DialogueState.PROCESSING_CORRECTION, DialogueState.UPDATING_CONFIRMED_EVIDENCE):
                DialogueStateMachine.apply_transition(conv, DialogueState.EXTRACTING_OBSERVATIONS, "extract_observations", turn_id)
                cur_dstate = DialogueState.EXTRACTING_OBSERVATIONS

            ctx_interp = interpret_contextual_answer(message, active_q, nlp_out, refs, active_symptom=ctx.get("active_symptom"))
            if ctx_interp.get("ambiguous_references"):
                ambiguous_refs = list(ctx_interp["ambiguous_references"])

            # Attach duration/severity/attribute updates to linked anchor proposal if non-ambiguous
            if ctx_interp.get("linked_attributes") and not ambiguous_refs:
                tgt_eid = ctx_interp.get("linked_attribute_evidence_id")
                for p in props:
                    if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED") and (tgt_eid is None or p["evidence_id"] == tgt_eid):
                        p.setdefault("clinical_attributes", {}).update(ctx_interp["linked_attributes"])
                        break

            # Build structured pending proposals from contextual answer + extracted NLP evidence
            nlp_for_props = dict(nlp_out)
            nlp_for_props["answer_parse"] = ctx_interp.get("active_question_answer")
            next_rev = sess["revision"] + 1
            cand_props = self.svc._build_proposals_from_nlp(
                session_id, next_rev, nlp_for_props, active_question=active_q,
                proposal_ttl_seconds=int(self.cfg.get("proposal_ttl_seconds", 900)),
            )

            # Check contradictions against confirmed observations & same-turn text BEFORE adding proposals
            contradictions = detect_contradictions(
                message, cand_props, observed, conv.get("confirmed_attributes") or {}, nlp_out
            )
            if contradictions:
                conv.setdefault("contradictions", []).extend(contradictions)

            # Only supersede old unconfirmed proposals matching identical evidence_id & stage new proposals
            new_eids = {p["evidence_id"] for p in cand_props}
            for ep in props:
                if ep.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED") and ep["evidence_id"] in new_eids:
                    ep["status"] = "SUPERSEDED"
            props.extend(cand_props)
            newly_staged_props = cand_props

        # Add any new NLP clarifications cleanly
        for nc in nlp_out.get("clarification_requests") or []:
            if not any(c.get("clarification_id") == nc.get("clarification_id") for c in pending_clars):
                pending_clars.append(nc)

        active_props = [p for p in props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        chosen_clar, remaining_clars = select_next_clarification(
            conv, pending_clars, ambiguous_refs, contradictions,
            max_attempts=int(self.cfg.get("max_clarification_attempts_per_concept", 2)),
        )
        # Guided recovery for rejected initial proposals or unmapped complaints (never trap in empty AWAITING_INITIAL_COMPLAINT!)
        max_clar_cap = int(self.cfg.get("max_clarification_attempts_per_concept", 2))
        if not observed and not active_props and not active_q and chosen_clar is None and not safety_res.get("escalation_required"):
            if all_initial_rejected_this_turn:
                pg["rejected_initial_batches"] = int(pg.get("rejected_initial_batches", 0)) + 1
                if pg["rejected_initial_batches"] < max_clar_cap:
                    chosen_clar = {
                        "clarification_id": f"clar_rejected_init_{turn_id}",
                        "category": "REJECTED_INITIAL_PROPOSAL_RECOVERY",
                        "trigger_text": "rejected_initial_proposals",
                        "prompt": "I discarded those observations so none were recorded. Could you briefly describe another physical symptom you are having, or choose an option to continue or stop?",
                        "options": [
                            {"label": "Fever"}, {"label": "Cough"}, {"label": "Pain"},
                            {"label": "Shortness of breath"}, {"label": "Stop assessment"},
                        ],
                        "attempt": pg["rejected_initial_batches"],
                        "max_attempts": max_clar_cap,
                    }
                    custom_note = "Those initial proposals were rejected and excluded."
                else:
                    assessment_state_str = AssessmentState.INSUFFICIENT_EVIDENCE.value
                    payload["stopping_reason"] = "REJECTED_PROPOSALS_NO_CONFIRMED_EVIDENCE"
                    payload["abstained"] = True
            elif ("RESPOND_ABSTAIN_CLARIFY" in plan.steps or "RESPOND_OUT_OF_SCOPE" in plan.steps or new_unsupported) and (
                DialogueState(conv["dialogue_state"]) in (DialogueState.AWAITING_INITIAL_COMPLAINT, DialogueState.EXTRACTING_OBSERVATIONS, DialogueState.AWAITING_CLARIFICATION)
            ):
                pg["unsupported_turns"] = int(pg.get("unsupported_turns", 0)) + 1
                if pg["unsupported_turns"] <= 1:
                    chosen_clar = {
                        "clarification_id": f"clar_unsupported_init_{turn_id}",
                        "category": "UNSUPPORTED_EVIDENCE_MAPPING",
                        "trigger_text": message[:60],
                        "prompt": "I did not recognize a supported medical symptom from your description, so nothing was recorded. You can describe a symptom like fever, cough, shortness of breath, or pain, or stop the assessment.",
                        "options": [
                            {"label": "Fever"}, {"label": "Cough"}, {"label": "Pain"},
                            {"label": "Shortness of breath"}, {"label": "Stop assessment"},
                        ],
                        "attempt": 1,
                        "max_attempts": max_clar_cap,
                    }
                else:
                    assessment_state_str = AssessmentState.INSUFFICIENT_EVIDENCE.value
                    payload["stopping_reason"] = "UNSUPPORTED_PRESENTATION_NO_CONFIRMED_EVIDENCE"
                    payload["abstained"] = True

        # Question repetition / loop progress guard: prevent unintended stagnation cycles
        target_dstate = decide_next_dialogue_state(
            safety_escalated=bool(safety_res.get("escalation_required")),
            pending_proposals=active_props,
            active_clarification=chosen_clar,
            contradictions=contradictions,
            pending_question=active_q,
            assessment_state_str=assessment_state_str,
            has_confirmed_any=bool(observed),
            turn_number=turn_id,
        )
        sig_tuple = (
            target_dstate.value,
            active_q.get("evidence_id") if active_q else None,
            tuple(sorted(p["proposal_id"] for p in active_props)),
            chosen_clar.get("clarification_id") if chosen_clar else None,
        )
        prev_sig = pg.get("last_state_signature")
        is_meta_only = bool("HANDLE_PATIENT_INTERRUPTION" in plan.steps and len(plan.steps) == 1)
        if not evidence_confirmed_this_turn and not is_meta_only and prev_sig == list(sig_tuple):
            pg["repeated_state_cycles"] = int(pg.get("repeated_state_cycles", 0)) + 1
        elif evidence_confirmed_this_turn or newly_staged_props:
            pg["repeated_state_cycles"] = 0
        pg["last_state_signature"] = list(sig_tuple)
        pg["last_dialogue_state"] = target_dstate.value
        pg["last_pending_question_id"] = active_q.get("evidence_id") if active_q else None
        pg["last_pending_proposal_ids"] = [p["proposal_id"] for p in active_props]
        if active_q:
            q_cnts = pg.setdefault("question_attempt_counts", {})
            q_cnts[active_q["evidence_id"]] = int(q_cnts.get(active_q["evidence_id"], 0)) + 1

        max_no_prog = int(self.cfg.get("max_consecutive_no_progress_turns", 2))
        if int(pg.get("repeated_state_cycles", 0)) >= max_no_prog and target_dstate not in TERMINAL_DIALOGUE_STATES and not is_meta_only:
            assessment_state_str = AssessmentState.INSUFFICIENT_EVIDENCE.value
            payload["stopping_reason"] = "CONVERSATION_PROGRESS_GUARD_ABSTAINED"
            payload["abstained"] = True
            payload["pending_question"] = None
            active_q = None
            chosen_clar = None
            target_dstate = DialogueState.INSUFFICIENT_INFORMATION

        payload["pending_clarifications"] = remaining_clars
        payload["pending_proposals"] = props
        payload["proposal_audit_log"] = audit_log

        # Recompute Bayesian posterior strictly from CONFIRMED observed_answers ONLY!
        lp = self.svc._initial_log_posterior(payload.get("age"), payload.get("sex"), observed)
        probs = apply_temperature_scaling_log_probs(lp, self.svc.temperature)
        payload["log_posterior"] = lp.tolist()
        payload["safety_screen"] = safety_res

        # Recompute stopping criteria & next adaptive EIG question ONLY when confirmed evidence exists & no confirmation/clarification/contradiction blocks it
        if observed and (evidence_confirmed_this_turn or (active_q is None and not active_props and not chosen_clar and not contradictions)):
            next_q_cand = orchestrate_next_eig_question(
                self.svc, probs, observed, conv.get("skipped_questions") or [],
                payload.get("question_history") or [], payload.get("age"), payload.get("sex"),
            )
            best_eig = float(next_q_cand["expected_information_gain_bits"]) if next_q_cand else None
            stop_dec = evaluate_stopping_criteria(
                posterior_probs=probs,
                questions_asked=int(payload.get("questions_asked", 0)),
                max_questions=int(payload.get("max_questions", self.svc.settings.default_max_questions)),
                best_eig=best_eig,
                min_eig_threshold=self.svc.settings.min_eig_threshold,
                abstain_confidence_threshold=self.svc.settings.confidence_abstention_threshold,
                abstain_entropy_threshold=self.svc.settings.entropy_abstention_threshold,
                safety_escalation_triggered=bool(safety_res.get("escalation_required")),
            )
            if stop_dec.should_stop and observed:
                assessment_state_str = AssessmentState.INSUFFICIENT_EVIDENCE.value if stop_dec.abstain else AssessmentState.ASSESSMENT_COMPLETE.value
                payload["stopping_reason"] = stop_dec.reason
                payload["abstained"] = stop_dec.abstain
                payload["pending_question"] = None
                active_q = None
            elif next_q_cand is not None:
                payload["pending_question"] = next_q_cand
                if not any(q.get("evidence_id") == next_q_cand["evidence_id"] for q in payload.get("question_history", [])):
                    payload.setdefault("question_history", []).append({
                        "step": int(payload.get("questions_asked", 0)) + 1,
                        "evidence_id": next_q_cand["evidence_id"],
                        "eig_bits": next_q_cand["expected_information_gain_bits"],
                        "reason": next_q_cand["reason"],
                    })
                active_q = next_q_cand
        if active_q and "displayed_question" not in active_q:
            active_q = format_controlled_question(active_q, self.svc.evidence_questions)
            payload["pending_question"] = active_q

        # Re-evaluate target_dstate if EIG selected next_q after initial decide
        target_dstate = decide_next_dialogue_state(
            safety_escalated=bool(safety_res.get("escalation_required")),
            pending_proposals=active_props,
            active_clarification=chosen_clar,
            contradictions=contradictions,
            pending_question=active_q,
            assessment_state_str=assessment_state_str,
            has_confirmed_any=bool(observed),
            turn_number=turn_id,
        ) if assessment_state_str != AssessmentState.INSUFFICIENT_EVIDENCE.value else DialogueState.INSUFFICIENT_INFORMATION
        # Ensure clean legal state machine transition path
        cur_after = DialogueState(conv["dialogue_state"])
        if target_dstate != cur_after:
            if cur_after == DialogueState.UPDATING_CONFIRMED_EVIDENCE and target_dstate == DialogueState.AWAITING_MEDICAL_ANSWER:
                DialogueStateMachine.apply_transition(conv, DialogueState.SELECTING_NEXT_QUESTION, "eig_select", turn_id)
            DialogueStateMachine.apply_transition(conv, target_dstate, "dialogue_policy", turn_id)

        if target_dstate == DialogueState.AWAITING_EVIDENCE_CONFIRMATION:
            resp_type = ResponseType.CORRECTION_CONFIRMATION if corr_info["correction_kind"] != "NO_CORRECTION" else ResponseType.EVIDENCE_CONFIRMATION
        elif target_dstate == DialogueState.RESOLVING_CONTRADICTION:
            resp_type = ResponseType.CONTRADICTION_RESOLUTION
            if not chosen_clar and contradictions:
                chosen_clar = {"clarification_id": f"clar_contra_{turn_id}", "prompt": contradictions[0]["clarification_prompt"], "options": []}
        elif target_dstate == DialogueState.AWAITING_CLARIFICATION:
            resp_type = ResponseType.CLARIFICATION
        elif target_dstate == DialogueState.ASSESSMENT_COMPLETE:
            resp_type = ResponseType.SESSION_COMPLETION
        elif target_dstate == DialogueState.INSUFFICIENT_INFORMATION:
            resp_type = ResponseType.INSUFFICIENT_INFORMATION
        elif target_dstate == DialogueState.AWAITING_MEDICAL_ANSWER:
            resp_type = ResponseType.MEDICAL_QUESTION
        elif "RESPOND_OUT_OF_SCOPE" in plan.steps:
            resp_type = ResponseType.UNSUPPORTED_CONCEPT_EXPLANATION
            custom_note = "I can only assist with symptom assessment and medical questions within the SympAkin research scope."
        elif "RESPOND_ABSTAIN_CLARIFY" in plan.steps:
            resp_type = ResponseType.INITIAL_COMPLAINT_REQUEST
            custom_note = "I could not recognize specific symptoms from that message. Could you describe what physical symptoms you are feeling?"
        elif "RESPOND_GREETING" in plan.steps:
            resp_type = ResponseType.GREETING

        diff_top = None
        if target_dstate == DialogueState.ASSESSMENT_COMPLETE:
            ranked_idx = np.argsort(-probs)[:3]
            diff_top = [{"canonical_name": self.svc.diseases[int(i)]["canonical_name"], "calibrated_benchmark_score": float(probs[int(i)])} for i in ranked_idx]

        msg, speech, pres = generate_grounded_response(
            dialogue_state=target_dstate,
            response_type=resp_type,
            pending_proposals=active_props,
            pending_question=active_q,
            clarification_req=chosen_clar,
            unsupported_concepts=new_unsupported,
            evidence_questions=self.svc.evidence_questions,
            safety_screen=safety_res,
            custom_note=custom_note,
            differential_top=diff_top,
        )
        return self._commit_turn(
            session_id, sess, payload, conv, assessment_state_str,
            target_dstate, intent_res.priority_ordered_intents,
            msg, speech, resp_type, active_q, active_props, chosen_clar,
            new_unsupported, safety_res, req_hash, idempotency_key, nlp_out, pres, degraded,
            differential_summary=diff_top or [],
        )

    def _build_interruption_note(self, message: str, intents: list[PatientIntent], sess_row: dict[str, Any]) -> str:
        payload = sess_row["payload"]
        pq = payload.get("pending_question")
        low = message.lower()
        notes: list[str] = []
        if PatientIntent.REQUEST_SUMMARY in intents:
            s = build_structured_summary_payload(sess_row, self.svc.evidence_questions)
            pres = [x["question_en"] for x in s["confirmed_present_symptoms"]]
            abss = [x["question_en"] for x in s["confirmed_absent_symptoms"]]
            notes.append(f"Confirmed summary: Present={len(pres)} ({', '.join(pres[:4]) or 'none'}), Absent={len(abss)}, Pending confirmation={len(s['pending_unconfirmed_proposals'])}.")
        if PatientIntent.REQUEST_REPEAT in intents and pq:
            notes.append(f"Repeating question: {pq.get('displayed_question') or pq.get('question_text')}")
        if PatientIntent.ASK_QUESTION_MEANING in intents and pq:
            notes.append(f"This question ('{pq.get('question_text')}') helps clarify whether this symptom applies to you so the Bayesian model can narrow possibilities cleanly.")
        if PatientIntent.REQUEST_EXPLANATION in intents:
            if "how many" in low and "question" in low:
                max_q = int(payload.get("max_questions", self.svc.settings.default_max_questions))
                asked = int(payload.get("questions_asked", 0))
                notes.append(f"Asked {asked} questions so far (upper budget {max_q}); adaptive stopping depends on how much uncertainty remains after your confirmed answers.")
            elif any(w in low for w in ("think i have", "diagnosis", "could it be", "differential")):
                lp = np.asarray(payload["log_posterior"], dtype=np.float64)
                probs = apply_temperature_scaling_log_probs(lp, self.svc.temperature)
                if not payload.get("observed_answers"):
                    notes.append("No confirmed medical evidence has been recorded yet; confirm symptoms first to compute research differential scores (not a clinical diagnosis).")
                else:
                    idx = int(np.argmax(probs))
                    notes.append(f"Top research model candidate currently: {self.svc.diseases[idx]['canonical_name']} (research score={float(probs[idx]):.3f}, not a validated clinical diagnosis).")
            elif pq:
                notes.append(f"Reason for asking: {pq.get('reason', 'Maximizes expected information gain over remaining conditions.')}")
        return " ".join(notes) or "Please answer the current prompt when ready."

    def _commit_turn(
        self,
        session_id: str,
        sess: dict[str, Any],
        payload: dict[str, Any],
        conv: dict[str, Any],
        assessment_state_str: str,
        dialogue_state: DialogueState,
        intents: list[PatientIntent],
        assistant_message: str,
        speech_text: str,
        response_type: ResponseType,
        pending_question: dict[str, Any] | None,
        active_proposals: list[dict[str, Any]],
        clarification_req: dict[str, Any] | None,
        unsupported: list[dict[str, Any]],
        safety_res: dict[str, Any],
        req_hash: str,
        idempotency_key: str | None,
        nlp_out: dict[str, Any],
        pres_meta: dict[str, Any],
        degraded: bool,
        differential_summary: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        turn_id = int(conv["turn_number"])
        update_conversation_memory(
            conv,
            turn_id=turn_id,
            user_text=payload["free_texts"][-1] if payload.get("free_texts") else "",
            assistant_text=assistant_message,
            recognized_intents=[i.value for i in intents],
            extracted_entities=list(nlp_out.get("extracted_entities") or []),
            pending_question=pending_question,
            active_clarification_id=clarification_req.get("clarification_id") if clarification_req else None,
            max_recent_turns=int(self.cfg.get("max_recent_turns", 8)),
            store_raw_text=bool(self.cfg.get("log_raw_patient_text", False)),
        )
        out = ConversationResponse(
            session_id=session_id,
            revision=sess["revision"] + 1,
            turn_id=turn_id,
            dialogue_state=dialogue_state,
            recognized_intents=intents,
            assistant_message=assistant_message,
            speech_friendly_text=speech_text,
            response_type=response_type,
            pending_question=pending_question,
            pending_proposals=active_proposals,
            clarification_request=clarification_req,
            confirmed_evidence_count=len(payload.get("observed_answers") or {}),
            unsupported_observations=list(conv.get("unsupported_concepts") or []),
            safety_status=safety_res,
            assessment_status=assessment_state_str,
            allowed_actions=_allowed_actions_for_state(dialogue_state, bool(active_proposals), bool(pending_question), bool(clarification_req)),
            requires_confirmation=bool(active_proposals),
            degraded_mode=degraded,
            model_versions={"conversation_engine": "4.1.0", **dict(nlp_out.get("model_versions") or {})},
            differential_summary=differential_summary or [],
            research_disclaimer=RESEARCH_DISCLAIMER,
            presentation_metadata=pres_meta,
            idempotent_replay=False,
        )
        out_json = out.model_dump(mode="json")
        conv["last_turn_response"] = out_json
        upd = self.svc.sessions.atomic_update(
            session_id=session_id,
            expected_revision=sess["revision"],
            new_state=assessment_state_str,
            new_payload=payload,
            idempotency_key=idempotency_key,
            idempotent_response=out_json,
            request_hash=req_hash,
        )
        out_json["revision"] = upd["revision"]
        return out_json

    def get_state(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.svc.sessions.get_session(session_id, session_token)
        return build_dialogue_state_view(sess, self.svc.manifest, self.svc.settings.nlp_license_profile)

    def get_summary(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.svc.sessions.get_session(session_id, session_token)
        out = build_structured_summary_payload(sess, self.svc.evidence_questions)
        if sess["payload"].get("research_mode", "LEGACY_BAYESIAN") != "LEGACY_BAYESIAN":
            out["multi_engine_research_summary"] = self.svc.get_session_research_summary(session_id, session_token)
        return out

    def get_history(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.svc.sessions.get_session(session_id, session_token)
        conv = (sess["payload"].get("conversation") or {})
        return {
            "session_id": session_id,
            "revision": sess["revision"],
            "turn_number": int(conv.get("turn_number", 0)),
            "dialogue_state": conv.get("dialogue_state"),
            "recent_turns": list((conv.get("short_term_memory") or {}).get("recent_turns") or []),
            "state_history": list(conv.get("state_history") or []),
        }

    def pause(self, session_id: str, session_token: str, expected_revision: int | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
        return self.process_message(session_id, session_token, "pause session", expected_revision=expected_revision, idempotency_key=idempotency_key)

    def resume(self, session_id: str, session_token: str, expected_revision: int | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
        return self.process_message(session_id, session_token, "resume session", expected_revision=expected_revision, idempotency_key=idempotency_key)

    def finish(self, session_id: str, session_token: str, expected_revision: int | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
        return self.process_message(session_id, session_token, "stop assessment", expected_revision=expected_revision, idempotency_key=idempotency_key)

    def delete(self, session_id: str, session_token: str) -> dict[str, str]:
        return self.svc.delete_session(session_id, session_token)
