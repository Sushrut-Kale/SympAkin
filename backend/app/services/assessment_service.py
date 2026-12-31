"""Phase 9 Assessment Service: Deterministic State Machine, Probabilistic Inference, EIG, Safety & KG."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()
sys.path.insert(0, str(ROOT))

from backend.app.config.settings import Settings  # noqa: E402
from backend.app.core.exceptions import (  # noqa: E402
    InvalidStateTransitionError,
    ModelArtifactError,
    SafetySubsystemUnavailableError,
    ValidationInputError,
)
from backend.app.explainability.explainer import build_assessment_explanation  # noqa: E402
from backend.app.inference.math_engine import (  # noqa: E402
    EPS,
    apply_temperature_scaling_log_probs,
    binary_evidence_log_likelihood,
    shannon_entropy_bits,
)
from backend.app.knowledge_graph.retriever import KnowledgeGraphRetriever  # noqa: E402
from backend.app.questioning.eig_policy import (  # noqa: E402
    evaluate_stopping_criteria,
    filter_eligible_evidences,
    select_next_question_eig,
)
from backend.app.safety.screener import SafetyScreener, SafetySubsystemError  # noqa: E402
from backend.app.schemas.assessment import (  # noqa: E402
    ALLOWED_TRANSITIONS,
    AssessmentState,
    TERMINAL_STATES,
)
from backend.app.sessions.repository import SessionRepository  # noqa: E402
from backend.app.terminology.resolver import TerminologyResolver  # noqa: E402
from ml.model_registry.registry import ModelCompatibilityError, load_verified_bayesian_artifact  # noqa: E402
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline  # noqa: E402
from nlp.integration.evidence_mapper import CANONICAL_TO_DDXPLUS  # noqa: E402
from nlp.worker.worker_client import LocalNLPWorkerClient, WorkerUnavailableError  # noqa: E402
from voice.workers.voice_worker_client import VoiceWorkerClient, VoiceWorkerUnavailableError  # noqa: E402


RESEARCH_DISCLAIMER = (
    "SympAkin V3 is an adaptive medical assessment research prototype only. "
    "Calibrated benchmark scores reflect DDXPlus synthetic pathology priors and are NOT clinical diagnostic probabilities."
)


class AssessmentService:
    """Stateful orchestrator enforcing state machine, safety, privacy, and leakage boundaries."""

    def __init__(
        self,
        settings: Settings,
        safety_screener: SafetyScreener | None = None,
        nlp_pipeline: HybridMedicalNLPPipeline | None = None,
    ) -> None:
        self.settings = settings
        try:
            arrays, manifest = load_verified_bayesian_artifact(
                settings.model_dir,
                expected_dataset_version=settings.dataset_snapshot_version,
            )
        except ModelCompatibilityError as exc:
            raise ModelArtifactError(str(exc)) from exc

        meta_p = settings.model_dir / "ddxplus_metadata.json"
        if not meta_p.exists():
            raise ModelArtifactError(f"Missing model metadata file: {meta_p}")
        meta = json.loads(meta_p.read_text(encoding="utf-8"))

        self.manifest = manifest
        self.diseases: list[dict[str, Any]] = meta["diseases"]
        self.vocab_tokens: list[str] = meta["vocab_tokens"]
        self.token_to_idx: dict[str, int] = meta["token_to_idx"]
        self.base_evidences: list[str] = meta["base_evidences"]
        self.base_ev_to_idx: dict[str, int] = meta["base_evidence_to_idx"]
        self.evidence_questions: dict[str, dict[str, Any]] = meta["evidence_questions"]

        self.prior_probs: np.ndarray = arrays["prior_probs"]
        self.log_prior: np.ndarray = arrays["log_prior"]
        self.p_tok_given_d: np.ndarray = arrays["p_tok_given_d"]
        self.p_base_given_d: np.ndarray = arrays["p_base_given_d"]
        self.p_sex_m_given_d: np.ndarray = arrays["p_sex_m_given_d"]
        self.p_age_b_given_d: np.ndarray = arrays["p_age_b_given_d"]
        self.age_edges: np.ndarray = arrays["age_edges"]
        self.temperature: float = float(arrays["temperature"][0])

        self.terminology = TerminologyResolver(meta_p)
        self.kg_retriever = KnowledgeGraphRetriever()
        self.safety = safety_screener if safety_screener is not None else SafetyScreener(initialized=True)
        secret_src = os.environ.get("SYMPAKIN_PROPOSAL_HMAC_KEY") or settings.admin_key
        if not secret_src:
            key_file = settings.session_db_path.parent / ".sympakin_proposal_hmac.key"
            key_file.parent.mkdir(parents=True, exist_ok=True)
            if key_file.exists():
                secret_src = key_file.read_text(encoding="utf-8").strip()
            if not secret_src:
                secret_src = secrets.token_hex(32)
                key_file.write_text(secret_src, encoding="utf-8")
        self._proposal_hmac_secret: bytes = hashlib.sha256(f"sympakin-proposal-v5er:{secret_src}".encode("utf-8")).digest()
        self._assoc_readiness: dict[str, Any] = {"state": "COLD", "warmed_bundles": [], "last_error": None}
        self.sessions = SessionRepository(
            db_path=settings.session_db_path,
            ttl_seconds=settings.session_ttl_seconds,
        )
        self._reasoning_coordinator: Any | None = None
        self._coord_lock = __import__("threading").Lock()
        self._owns_worker = False
        self._owns_voice_worker = False
        self.voice_client: VoiceWorkerClient | None = None

        spawn_nlp_auto = (
            nlp_pipeline is None
            and not settings.nlp_worker_url
            and settings.nlp_auto_spawn_worker
            and settings.nlp_license_profile == "research_only"
        )
        spawn_voice_auto = (not settings.voice_worker_url) and settings.voice_auto_spawn_worker

        worker_client = None
        if nlp_pipeline is None and settings.nlp_worker_url:
            worker_client = LocalNLPWorkerClient(
                base_url=settings.nlp_worker_url,
                token=settings.nlp_worker_token,
                license_profile=settings.nlp_license_profile,
            )
        if settings.voice_worker_url:
            self.voice_client = VoiceWorkerClient(
                base_url=settings.voice_worker_url,
                token=settings.voice_worker_token,
            )

        if spawn_nlp_auto or spawn_voice_auto:
            from concurrent.futures import ThreadPoolExecutor

            def _boot_nlp():
                try:
                    c = LocalNLPWorkerClient(license_profile=settings.nlp_license_profile, auto_spawn=True)
                    return c
                except WorkerUnavailableError:
                    return None

            def _boot_voice():
                try:
                    return VoiceWorkerClient(auto_spawn=True)
                except VoiceWorkerUnavailableError:
                    return None

            with ThreadPoolExecutor(max_workers=2) as pool:
                f_nlp = pool.submit(_boot_nlp) if spawn_nlp_auto else None
                f_voice = pool.submit(_boot_voice) if spawn_voice_auto else None
                if f_nlp is not None:
                    worker_client = f_nlp.result()
                    if worker_client is not None:
                        self._owns_worker = True
                if f_voice is not None:
                    self.voice_client = f_voice.result()
                    if self.voice_client is not None:
                        self._owns_voice_worker = True

        if nlp_pipeline is not None:
            self.nlp_pipeline = nlp_pipeline
        else:
            self.nlp_pipeline = HybridMedicalNLPPipeline(
                license_profile=settings.nlp_license_profile,
                worker_client=worker_client,
                allow_fallback_to_rules=True,
            )

    def shutdown(self) -> None:
        if self._reasoning_coordinator is not None:
            self._reasoning_coordinator.shutdown()
        if self._owns_worker and getattr(self.nlp_pipeline, "worker_client", None) is not None:
            self.nlp_pipeline.worker_client.shutdown()
        if self._owns_voice_worker and self.voice_client is not None:
            self.voice_client.shutdown()

    @property
    def reasoning_coordinator(self):
        if self._reasoning_coordinator is None:
            with self._coord_lock:
                if self._reasoning_coordinator is None:
                    from backend.app.reasoning.reasoning_coordinator import ReasoningCoordinator
                    self._reasoning_coordinator = ReasoningCoordinator(self)
        return self._reasoning_coordinator

    def _assert_transition(self, cur: AssessmentState, target: AssessmentState) -> None:
        if target not in ALLOWED_TRANSITIONS[cur]:
            raise InvalidStateTransitionError(cur.value, target.value)

    def _initial_log_posterior(
        self,
        age: float | None,
        sex: str | None,
        observed_answers: dict[str, dict[str, Any]],
    ) -> np.ndarray:
        lp = self.log_prior.copy()
        if sex == "M":
            lp += np.log(np.clip(self.p_sex_m_given_d, EPS, 1.0 - EPS))
        elif sex == "F":
            lp += np.log(np.clip(1.0 - self.p_sex_m_given_d, EPS, 1.0 - EPS))
        if age is not None:
            ab = int(np.searchsorted(self.age_edges[1:-1], float(age), side="right"))
            lp += np.log(np.clip(self.p_age_b_given_d[ab, :], EPS, 1.0 - EPS))

        for eid, ans_obj in observed_answers.items():
            lp += self._delta_for_observation(eid, ans_obj["presence_status"], ans_obj.get("value"))
        return lp

    def _delta_for_observation(
        self,
        eid: str,
        presence_status: str,
        value: Any = None,
    ) -> np.ndarray:
        st = presence_status.upper()
        if st in ("UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"):
            return np.zeros(len(self.diseases), dtype=np.float64)

        # If categorical/multi-choice token exists in training vocab, use exact token likelihood when PRESENT
        if st == "PRESENT" and value is not None:
            tok = f"{eid}@{value}"
            if tok in self.token_to_idx:
                ti = self.token_to_idx[tok]
                return np.log(np.clip(self.p_tok_given_d[ti, :], EPS, 1.0 - EPS))

        b_idx = self.base_ev_to_idx.get(eid)
        if b_idx is None:
            return np.zeros(len(self.diseases), dtype=np.float64)
        return binary_evidence_log_likelihood(self.p_base_given_d[b_idx, :], st)

    def _format_question(self, qscore) -> dict[str, Any] | None:
        if qscore is None:
            return None
        em = self.evidence_questions.get(qscore.evidence_id, {})
        return {
            "evidence_id": qscore.evidence_id,
            "question_text": qscore.question_text,
            "data_type": qscore.data_type,
            "possible_values": em.get("possible_values", []),
            "expected_information_gain_bits": round(qscore.expected_information_gain, 6),
            "reason": qscore.reason,
        }

    def start_assessment(
        self,
        age: float | None,
        sex: str | None,
        chief_complaint: str,
        max_questions: int | None = None,
        include_kg_context: bool = True,
        research_mode: str = "LEGACY_BAYESIAN",
        license_profile: str = "unrestricted",
        explicit_setting: str | None = None,
    ) -> dict[str, Any]:
        from backend.app.reasoning.license_guard import validate_session_license
        from backend.app.reasoning.schemas import ResearchMode
        try:
            rm = ResearchMode(str(getattr(research_mode, "value", research_mode)))
            lic = validate_session_license(license_profile)
        except Exception as exc:
            raise ValidationInputError(str(exc)) from exc
        try:
            self.safety.verify_available()
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        matches = self.terminology.resolve_ddxplus_evidence(chief_complaint, top_k=3)
        top_conf = float(matches[0]["confidence"]) if matches else 0.0
        observed_answers: dict[str, dict[str, Any]] = {}
        if matches and top_conf >= 0.5:
            init_eid = matches[0]["evidence_id"]
            observed_answers[init_eid] = {"presence_status": "PRESENT", "value": None}

        lp = self._initial_log_posterior(age, sex, observed_answers)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)

        try:
            safety_res = self.safety.screen(
                free_text_inputs=[chief_complaint],
                observed_answers=observed_answers,
                posterior_probs=probs,
                mapped_initial_confidence=top_conf,
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        max_q = max_questions or self.settings.default_max_questions
        stopping_reason = None
        abstained = False
        next_q = None
        q_history: list[dict[str, Any]] = []

        cur_state = AssessmentState.CREATED
        self._assert_transition(cur_state, AssessmentState.SAFETY_SCREENING)
        cur_state = AssessmentState.SAFETY_SCREENING

        if safety_res.escalation_required:
            target_state = AssessmentState.ESCALATION_REQUIRED
            stopping_reason = "EMERGENCY_ESCALATION_TRIGGERED"
        elif safety_res.status == "UNSUPPORTED_PRESENTATION":
            target_state = AssessmentState.UNSUPPORTED_PRESENTATION
            stopping_reason = "UNSUPPORTED_PRESENTATION"
            abstained = True
        else:
            eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed_answers, age, sex)
            qscore = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)
            next_q = self._format_question(qscore)
            if next_q is None:
                target_state = AssessmentState.INSUFFICIENT_EVIDENCE
                stopping_reason = "ELIGIBLE_QUESTIONS_EXHAUSTED"
                abstained = True
            else:
                target_state = AssessmentState.QUESTION_PENDING
                q_history.append({"step": 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]})

        self._assert_transition(cur_state, target_state)

        payload = {
            "age": age,
            "sex": sex,
            "chief_complaint": chief_complaint,
            "free_texts": [chief_complaint],
            "include_kg_context": include_kg_context,
            "max_questions": max_q,
            "mapped_initial_evidence": matches,
            "observed_answers": observed_answers,
            "log_posterior": lp.tolist(),
            "questions_asked": 0,
            "pending_question": next_q,
            "question_history": q_history,
            "stopping_reason": stopping_reason,
            "abstained": abstained,
            "safety_screen": asdict(safety_res),
            "research_mode": rm.value,
            "license_profile": lic,
            "explicit_setting": explicit_setting,
        }

        sid, token, meta = self.sessions.create_session(
            model_version=f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            dataset_version=self.manifest["training_dataset_version"],
            state=target_state.value,
            payload=payload,
        )

        return {
            "session_id": sid,
            "session_token": token,
            "state": target_state,
            "revision": meta["revision"],
            "model_version": f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            "dataset_version": self.manifest["training_dataset_version"],
            "mapped_initial_evidence": matches,
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "research_disclaimer": RESEARCH_DISCLAIMER,
        }

    def submit_answer(
        self,
        session_id: str,
        session_token: str,
        evidence_id: str,
        presence_status: str,
        value: Any = None,
        free_text_note: str | None = None,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
        is_correction: bool = False,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        eid = evidence_id.strip()
        pst_upper = presence_status.upper()
        req_hash = hashlib.sha256(
            json.dumps(
                {
                    "evidence_id": eid,
                    "presence_status": pst_upper,
                    "value": value,
                    "free_text_note": free_text_note,
                    "is_correction": bool(is_correction),
                },
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()

        if idempotency_key:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached

        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)

        rev = sess["revision"]
        if expected_revision is not None and expected_revision != rev:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        if eid not in self.evidence_questions:
            raise ValidationInputError(f"Unknown DDXPlus evidence_id '{eid}'.")

        if pst_upper == "PRESENT" and value is not None:
            em = self.evidence_questions[eid]
            dtype = str(em.get("data_type", "B")).upper()
            poss = [str(x) for x in (em.get("possible_values") or [])]
            if dtype in ("C", "M") and poss and str(value) not in poss:
                raise ValidationInputError(
                    f"Invalid value '{value}' for {dtype}-type evidence '{eid}'. Permitted values: {poss}"
                )

        self._assert_transition(cur_state, AssessmentState.PROCESSING_ANSWER)

        payload = sess["payload"]
        observed = payload["observed_answers"]
        was_observed = eid in observed
        if was_observed and not is_correction:
            raise ValidationInputError(f"Evidence '{eid}' was already submitted in this session; set is_correction=true to revise it.")

        observed[eid] = {"presence_status": pst_upper, "value": value}
        if free_text_note:
            payload["free_texts"].append(free_text_note)

        if is_correction and was_observed:
            lp = self._initial_log_posterior(payload["age"], payload["sex"], observed)
            q_asked = int(payload["questions_asked"])
            payload.setdefault("proposal_audit_log", []).append({
                "proposal_id": None,
                "evidence_id": eid,
                "action": "CORRECT",
                "final_assertion": pst_upper,
                "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            })
        else:
            lp = np.asarray(payload["log_posterior"], dtype=np.float64)
            lp = lp + self._delta_for_observation(eid, pst_upper, value)
            q_asked = int(payload["questions_asked"]) + 1
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)

        try:
            safety_res = self.safety.screen(
                free_text_inputs=payload["free_texts"],
                observed_answers=observed,
                posterior_probs=probs,
                mapped_initial_confidence=1.0,
                min_likelihood_ratio_support=float(np.max(lp)),
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed, payload["age"], payload["sex"])
        cand_q = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)

        stop_dec = evaluate_stopping_criteria(
            posterior_probs=probs,
            questions_asked=q_asked,
            max_questions=int(payload["max_questions"]),
            best_eig=cand_q.expected_information_gain if cand_q else None,
            min_eig_threshold=self.settings.min_eig_threshold,
            abstain_confidence_threshold=self.settings.confidence_abstention_threshold,
            abstain_entropy_threshold=self.settings.entropy_abstention_threshold,
            safety_escalation_triggered=safety_res.escalation_required,
        )

        self._assert_transition(AssessmentState.PROCESSING_ANSWER, AssessmentState.SAFETY_SCREENING)

        next_q = None
        if stop_dec.should_stop:
            if safety_res.escalation_required:
                target_state = AssessmentState.ESCALATION_REQUIRED
            elif stop_dec.abstain:
                target_state = AssessmentState.INSUFFICIENT_EVIDENCE
            else:
                target_state = AssessmentState.ASSESSMENT_COMPLETE
            stopping_reason = stop_dec.reason
        else:
            target_state = AssessmentState.QUESTION_PENDING
            stopping_reason = None
            next_q = self._format_question(cand_q)
            if next_q:
                payload["question_history"].append(
                    {"step": q_asked + 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]}
                )

        self._assert_transition(AssessmentState.SAFETY_SCREENING, target_state)

        payload["log_posterior"] = lp.tolist()
        payload["questions_asked"] = q_asked
        payload["pending_question"] = next_q
        payload["stopping_reason"] = stopping_reason
        payload["abstained"] = stop_dec.abstain
        payload["safety_screen"] = asdict(safety_res)

        resp = {
            "session_id": session_id,
            "state": target_state,
            "revision": rev + 1,
            "questions_asked": q_asked,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "stopping_reason": stopping_reason,
            "idempotent_replay": False,
        }
        upd = self.sessions.atomic_update(
            session_id=session_id,
            expected_revision=rev,
            new_state=target_state.value,
            new_payload=payload,
            idempotency_key=idempotency_key,
            idempotent_response={**resp, "state": target_state.value},
            request_hash=req_hash,
        )
        resp["revision"] = upd["revision"]
        return resp

    def get_next_question(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        return {
            "session_id": session_id,
            "state": AssessmentState(sess["state"]),
            "next_question": sess["payload"].get("pending_question"),
            "stopping_reason": sess["payload"].get("stopping_reason"),
        }

    def get_state(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        active_props = [p for p in (payload.get("pending_proposals") or []) if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        return {
            "session_id": session_id,
            "state": AssessmentState(sess["state"]),
            "revision": sess["revision"],
            "model_version": sess["model_version"],
            "dataset_version": sess["dataset_version"],
            "questions_asked": int(payload["questions_asked"]),
            "observed_evidence_count": len(payload["observed_answers"]),
            "pending_proposals_count": len(active_props),
            "confirmation_policy": payload.get("confirmation_policy", "POLICY_C_CONFIRMATION_FIRST"),
            "shannon_entropy_bits": round(shannon_entropy_bits(probs), 4),
            "safety_screen": payload["safety_screen"],
            "created_at": sess["created_at"],
            "updated_at": sess["updated_at"],
            "expires_at": sess["expires_at"],
        }

    def get_differential(self, session_id: str, session_token: str, top_k: int = 5) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        ranked_idx = np.argsort(-probs)[:top_k]

        candidates = []
        for rank, idx in enumerate(ranked_idx, start=1):
            d = self.diseases[int(idx)]
            kg_prof = self.kg_retriever.get_disease_profile(d["disease_id"]) if payload.get("include_kg_context", True) else None
            candidates.append(
                {
                    "rank": rank,
                    "disease_id": d["disease_id"],
                    "canonical_name": d["canonical_name"],
                    "calibrated_benchmark_score": round(float(probs[int(idx)]), 6),
                    "score_semantics": "CALIBRATED_BENCHMARK_POSTERIOR_NOT_CLINICAL_PROBABILITY",
                    "kg_profile": kg_prof,
                }
            )

        tier_b = []
        if payload.get("include_kg_context", True):
            tier_b = self.kg_retriever.retrieve_tier_b_associations([payload["chief_complaint"]], limit=5)

        return {
            "session_id": session_id,
            "state": AssessmentState(sess["state"]),
            "shannon_entropy_bits": round(shannon_entropy_bits(probs), 4),
            "abstained": bool(payload.get("abstained", False)),
            "stopping_reason": payload.get("stopping_reason"),
            "candidates": candidates,
            "tier_b_associations": tier_b,
            "research_disclaimer": RESEARCH_DISCLAIMER,
        }

    def get_explanation(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        return build_assessment_explanation(
            posterior_probs=probs,
            diseases=self.diseases,
            observed_answers=payload["observed_answers"],
            base_ev_to_idx=self.base_ev_to_idx,
            p_base_given_d=self.p_base_given_d,
            prior_probs=self.prior_probs,
            evidence_meta=self.evidence_questions,
            question_history=payload["question_history"],
            stopping_reason=payload.get("stopping_reason"),
            safety_result=payload["safety_screen"],
        )

    def finish_assessment(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            return {
                "session_id": session_id,
                "state": cur_state,
                "revision": sess["revision"],
                "stopping_reason": sess["payload"].get("stopping_reason") or "ALREADY_FINALIZED",
            }
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        h = shannon_entropy_bits(probs)
        top_p = float(np.max(probs))
        abstain = top_p < self.settings.confidence_abstention_threshold or h > self.settings.entropy_abstention_threshold
        target = AssessmentState.INSUFFICIENT_EVIDENCE if abstain else AssessmentState.ASSESSMENT_COMPLETE
        self._assert_transition(cur_state, target)
        payload["pending_question"] = None
        payload["stopping_reason"] = "USER_TERMINATED"
        payload["abstained"] = abstain
        upd = self.sessions.atomic_update(session_id, sess["revision"], target.value, payload)
        return {
            "session_id": session_id,
            "state": target,
            "revision": upd["revision"],
            "stopping_reason": "USER_TERMINATED",
        }

    def delete_session(self, session_id: str, session_token: str) -> dict[str, str]:
        self.sessions.delete_session(session_id, session_token)
        return {"session_id": session_id, "status": "DELETED"}

    # --- V4.0-D Natural-Language Assessment Endpoints Backing Methods ---

    def get_nlp_status(self) -> dict[str, Any]:
        return self.nlp_pipeline.runtime_status()

    def extract_nlp_preview(self, text: str, active_question: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.nlp_pipeline.analyze(text, active_question=active_question)

    def _validate_ddxplus_observation(self, eid: str, pst_upper: str, value: Any) -> None:
        if eid not in self.evidence_questions:
            raise ValidationInputError(f"Unknown DDXPlus evidence_id '{eid}'.")
        if pst_upper not in ("PRESENT", "ABSENT", "UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"):
            raise ValidationInputError(f"Invalid presence_status '{pst_upper}'.")
        if pst_upper == "PRESENT" and value is not None:
            em = self.evidence_questions[eid]
            dtype = str(em.get("data_type", "B")).upper()
            poss = [str(x) for x in (em.get("possible_values") or [])]
            if dtype in ("C", "M") and poss and str(value) not in poss:
                raise ValidationInputError(
                    f"Invalid value '{value}' for {dtype}-type evidence '{eid}'. Permitted values: {poss}"
                )

    def _compute_proposal_integrity(self, prop: dict[str, Any]) -> tuple[str, str]:
        """Compute deterministic canonical SHA-256 digest and server-keyed HMAC-SHA256 for proposal rows."""
        canonical_payload = {
            "proposal_id": prop["proposal_id"],
            "session_id": prop["session_id"],
            "assessment_id": prop.get("assessment_id", prop["session_id"]),
            "conversation_id": prop.get("conversation_id"),
            "session_revision": prop["session_revision"],
            "proposal_version": prop.get("proposal_version", "5.0-e-r"),
            "canonical_concept_id": prop.get("canonical_concept_id"),
            "evidence_id": prop["evidence_id"],
            "proposed_assertion": prop["proposed_assertion"],
            "proposed_value": prop.get("proposed_value"),
            "clinical_attributes": prop.get("clinical_attributes") or {},
            "confidence": prop.get("confidence") or {},
            "mapping_confidence": prop.get("mapping_confidence", 1.0),
            "provenance": prop.get("provenance") or {},
            "source_observation_ref": prop.get("source_observation_ref") or {},
            "created_at": prop.get("created_at"),
            "expires_at": prop.get("expires_at"),
            "is_correction_proposal": bool(prop.get("is_correction_proposal", False)),
            "supersedes_proposal_id": prop.get("supersedes_proposal_id"),
            "supersedes_evidence_id": prop.get("supersedes_evidence_id"),
        }
        canon_bytes = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        digest = hashlib.sha256(canon_bytes).hexdigest()
        tag = hmac.new(self._proposal_hmac_secret, digest.encode("utf-8"), hashlib.sha256).hexdigest()
        return digest, tag

    def _finalize_server_proposal(self, prop: dict[str, Any]) -> dict[str, Any]:
        prop.setdefault("assessment_id", prop["session_id"])
        prop.setdefault("conversation_id", None)
        prop.setdefault("proposal_version", "5.0-e-r")
        prop.setdefault("source_observation_ref", prop.get("original_span") or {})
        prop["canonical_observation"] = {
            "evidence_id": prop["evidence_id"],
            "canonical_concept_id": prop.get("canonical_concept_id", prop["evidence_id"]),
            "presence_status": prop["proposed_assertion"],
            "value": prop.get("proposed_value"),
            "clinical_attributes": prop.get("clinical_attributes") or {},
        }
        digest, tag = self._compute_proposal_integrity(prop)
        prop["proposal_digest"] = digest
        prop["proposal_hmac"] = tag
        return prop

    def _verify_server_proposal(self, prop: dict[str, Any], expected_session_id: str, now_iso: str) -> None:
        if prop.get("session_id") != expected_session_id or prop.get("assessment_id", prop.get("session_id")) != expected_session_id:
            raise ValidationInputError(f"Proposal '{prop.get('proposal_id')}' does not belong to session '{expected_session_id}'.")
        st = prop.get("status")
        if st not in ("AWAITING_CONFIRMATION", "PROPOSED"):
            raise ValidationInputError(f"Proposal '{prop.get('proposal_id')}' is no longer pending confirmation (status={st}).")
        exp_at = str(prop.get("expires_at") or "")
        if not exp_at or exp_at < now_iso:
            raise ValidationInputError(f"Proposal '{prop.get('proposal_id')}' has expired.")
        exp_digest, exp_hmac = self._compute_proposal_integrity(prop)
        if not prop.get("proposal_digest") or not hmac.compare_digest(str(prop["proposal_digest"]), exp_digest):
            raise ValidationInputError(f"Proposal '{prop.get('proposal_id')}' failed canonical digest verification.")
        if prop.get("proposal_hmac") and not hmac.compare_digest(str(prop["proposal_hmac"]), exp_hmac):
            raise ValidationInputError(f"Proposal '{prop.get('proposal_id')}' failed server HMAC authenticity verification.")

    def _build_proposals_from_nlp(
        self,
        session_id: str,
        session_revision: int,
        nlp_out: dict[str, Any],
        active_question: dict[str, Any] | None = None,
        proposal_ttl_seconds: int = 900,
    ) -> list[dict[str, Any]]:
        """Convert validated NLP extractions into structured AWAITING_CONFIRMATION proposals (Policy C)."""
        from datetime import datetime, timedelta, timezone
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        exp_iso = (now_dt + timedelta(seconds=proposal_ttl_seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")

        routing_by_eid: dict[str, dict[str, Any]] = {}
        for rt in nlp_out.get("decision_routing") or []:
            eid = rt.get("backend_evidence_id")
            if eid and eid not in routing_by_eid:
                routing_by_eid[eid] = rt

        entities_by_eid: dict[str, dict[str, Any]] = {}
        for ent in nlp_out.get("extracted_entities") or []:
            eid = ent.get("backend_evidence_id")
            if eid and eid not in entities_by_eid:
                entities_by_eid[eid] = ent

        proposals: list[dict[str, Any]] = []
        seen_eids: set[str] = set()
        idx = 0

        ans_p = nlp_out.get("answer_parse") or {}
        if active_question and ans_p.get("presence_status") in ("PRESENT", "ABSENT"):
            peid = str(active_question["evidence_id"])
            pst = str(ans_p["presence_status"]).upper()
            val = ans_p.get("value")
            self._validate_ddxplus_observation(peid, pst, val)
            idx += 1
            seen_eids.add(peid)
            span_obj = {"text": ans_p.get("notes") or active_question.get("question_text", ""), "start": 0, "end": 0}
            pid_u = f"prop_r{session_revision}_{peid}_{idx}_{secrets.token_hex(6)}"
            proposals.append(self._finalize_server_proposal({
                "proposal_id": pid_u,
                "session_id": session_id,
                "assessment_id": session_id,
                "conversation_id": session_id,
                "session_revision": session_revision,
                "proposal_version": "5.0-e-r",
                "canonical_concept_id": peid,
                "evidence_id": peid,
                "original_span": span_obj,
                "source_observation_ref": span_obj,
                "proposed_assertion": pst,
                "proposed_value": val,
                "clinical_attributes": {"from_active_question": True, "is_correction": bool(ans_p.get("is_correction", False))},
                "confidence": {"dialogue": float(ans_p.get("dialogue_confidence", 0.90)), "overall": float(ans_p.get("dialogue_confidence", 0.90))},
                "mapping_confidence": 1.0,
                "model_version": nlp_out.get("model_versions", {}),
                "provenance": {"source_dataset": "active_question_nl_answer", "extraction_method": "hybrid_answer_parser", "license_tier": nlp_out.get("license_profile", "unrestricted")},
                "ambiguity_status": "CLARIFICATION_REQUIRED" if ans_p.get("is_ambiguous") else "NONE",
                "validation_status": "VALIDATED_PENDING_CONFIRMATION",
                "status": "AWAITING_CONFIRMATION",
                "created_at": now_iso,
                "expires_at": exp_iso,
            }))

        for upd in nlp_out.get("accepted_evidence") or []:
            eid = str(upd["evidence_id"]).strip()
            pst = str(upd["presence_status"]).upper()
            val = upd.get("value")
            self._validate_ddxplus_observation(eid, pst, val)
            if eid in seen_eids:
                continue
            seen_eids.add(eid)
            idx += 1
            rt = routing_by_eid.get(eid, {})
            ent = entities_by_eid.get(eid, {})
            confs = rt.get("confidences") or {}
            span_obj = {"text": upd.get("source_observation") or ent.get("mention_text", ""), "start": ent.get("start"), "end": ent.get("end")}
            pid_u2 = f"prop_r{session_revision}_{eid}_{idx}_{secrets.token_hex(6)}"
            proposals.append(self._finalize_server_proposal({
                "proposal_id": pid_u2,
                "session_id": session_id,
                "assessment_id": session_id,
                "conversation_id": session_id,
                "session_revision": session_revision,
                "proposal_version": "5.0-e-r",
                "canonical_concept_id": ent.get("canonical_id") or eid,
                "evidence_id": eid,
                "original_span": span_obj,
                "source_observation_ref": span_obj,
                "proposed_assertion": pst,
                "proposed_value": val,
                "clinical_attributes": {
                    **(ent.get("attributes") or {}),
                    "temporality": ent.get("temporality", "CURRENT"),
                    "experiencer": ent.get("experiencer", "PATIENT"),
                },
                "confidence": confs or {"overall": float(ent.get("heuristic_confidence", 0.75))},
                "mapping_confidence": float(confs.get("evidence_mapping", 0.95)),
                "model_version": nlp_out.get("model_versions", {}),
                "provenance": {
                    "source_dataset": ent.get("source_dataset", "curated_rule"),
                    "extraction_method": ent.get("extraction_method", "hybrid_nlp"),
                    "license_tier": upd.get("license_tier", nlp_out.get("license_profile", "unrestricted")),
                },
                "ambiguity_status": "CLARIFICATION_REQUIRED" if ent.get("clarification_required") else "NONE",
                "validation_status": "VALIDATED_PENDING_CONFIRMATION",
                "status": "AWAITING_CONFIRMATION",
                "created_at": now_iso,
                "expires_at": exp_iso,
            }))

        return proposals

    def _expire_stale_proposals(self, proposals: list[dict[str, Any]]) -> None:
        from datetime import datetime, timezone
        now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for p in proposals:
            if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED") and p.get("expires_at", "") < now_s:
                p["status"] = "EXPIRED"

    def get_pending_proposals(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        props = list(payload.get("pending_proposals") or [])
        self._expire_stale_proposals(props)
        active = [p for p in props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        return {
            "session_id": session_id,
            "revision": sess["revision"],
            "confirmation_policy": payload.get("confirmation_policy", "POLICY_C_CONFIRMATION_FIRST"),
            "active_pending_count": len(active),
            "pending_proposals": active,
            "all_proposals": props,
            "proposal_audit_log": list(payload.get("proposal_audit_log") or []),
        }

    def start_assessment_nl(
        self,
        age: float | None,
        sex: str | None,
        chief_complaint_text: str,
        max_questions: int | None = None,
        include_kg_context: bool = True,
        confirmation_mode: str = "confirm_first",
        research_mode: str = "LEGACY_BAYESIAN",
        license_profile: str = "unrestricted",
        explicit_setting: str | None = None,
    ) -> dict[str, Any]:
        if confirmation_mode != "confirm_first":
            raise ValidationInputError("POLICY_C_CONFIRMATION_FIRST is mandatory; alternative confirmation_mode bypasses are prohibited.")
        from backend.app.reasoning.license_guard import validate_session_license
        from backend.app.reasoning.schemas import ResearchMode
        try:
            rm = ResearchMode(str(getattr(research_mode, "value", research_mode)))
            lic = validate_session_license(license_profile)
        except Exception as exc:
            raise ValidationInputError(str(exc)) from exc
        try:
            self.safety.verify_available()
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        import secrets
        sid = "sess_" + secrets.token_urlsafe(16)
        nlp_out = self.nlp_pipeline.analyze(chief_complaint_text)
        proposed_safety_map: dict[str, dict[str, Any]] = {}
        observed_answers: dict[str, dict[str, Any]] = {}
        mapped_initial: list[dict[str, Any]] = []

        for upd in nlp_out.get("accepted_evidence", []):
            eid = upd["evidence_id"]
            pst = upd["presence_status"]
            val = upd.get("value")
            self._validate_ddxplus_observation(eid, pst, val)
            proposed_safety_map[eid] = {"presence_status": pst, "value": val}

        proposals = self._build_proposals_from_nlp(sid, 1, nlp_out, active_question=None)
        policy_label = "POLICY_C_CONFIRMATION_FIRST"

        lp = self._initial_log_posterior(age, sex, observed_answers)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)

        # Independent safety screen inspects raw complaint text AND unconfirmed proposed red-flag evidence immediately!
        try:
            safety_res = self.safety.screen(
                free_text_inputs=[chief_complaint_text],
                observed_answers=proposed_safety_map,
                posterior_probs=probs,
                mapped_initial_confidence=1.0,
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        nlp_safety = nlp_out.get("safety_screen") or {}
        if nlp_safety.get("escalation_required") and not safety_res.escalation_required:
            safety_res.escalation_required = True
            safety_res.status = "ESCALATION_REQUIRED"

        max_q = max_questions or self.settings.default_max_questions
        stopping_reason = None
        abstained = False
        next_q = None
        q_history: list[dict[str, Any]] = []

        cur_state = AssessmentState.CREATED
        self._assert_transition(cur_state, AssessmentState.SAFETY_SCREENING)
        if safety_res.escalation_required:
            target_state = AssessmentState.ESCALATION_REQUIRED
            stopping_reason = "EMERGENCY_ESCALATION_TRIGGERED"
        elif safety_res.status == "UNSUPPORTED_PRESENTATION":
            target_state = AssessmentState.UNSUPPORTED_PRESENTATION
            stopping_reason = "UNSUPPORTED_PRESENTATION"
            abstained = True
        else:
            eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed_answers, age, sex)
            qscore = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)
            next_q = self._format_question(qscore)
            if next_q is None:
                target_state = AssessmentState.INSUFFICIENT_EVIDENCE
                stopping_reason = "ELIGIBLE_QUESTIONS_EXHAUSTED"
                abstained = True
            else:
                target_state = AssessmentState.QUESTION_PENDING
                q_history.append({"step": 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]})
        self._assert_transition(AssessmentState.SAFETY_SCREENING, target_state)

        pending_clars = list(nlp_out.get("clarification_requests") or [])
        active_proposals = [p for p in proposals if p.get("status") == "AWAITING_CONFIRMATION"]
        payload = {
            "age": age,
            "sex": sex,
            "chief_complaint": chief_complaint_text,
            "free_texts": [chief_complaint_text],
            "include_kg_context": include_kg_context,
            "max_questions": max_q,
            "confirmation_policy": policy_label,
            "mapped_initial_evidence": mapped_initial,
            "observed_answers": observed_answers,
            "pending_proposals": proposals,
            "proposal_audit_log": [],
            "log_posterior": lp.tolist(),
            "questions_asked": 0,
            "pending_question": next_q,
            "question_history": q_history,
            "stopping_reason": stopping_reason,
            "abstained": abstained,
            "safety_screen": asdict(safety_res),
            "pending_clarifications": pending_clars,
            "asked_clarification_keys": [],
            "research_mode": rm.value,
            "license_profile": lic,
            "explicit_setting": explicit_setting,
        }

        sid, token, meta = self.sessions.create_session(
            model_version=f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            dataset_version=self.manifest["training_dataset_version"],
            state=target_state.value,
            payload=payload,
            session_id_override=sid,
        )
        return {
            "session_id": sid,
            "session_token": token,
            "state": target_state,
            "revision": meta["revision"],
            "model_version": f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            "dataset_version": self.manifest["training_dataset_version"],
            "confirmation_policy": policy_label,
            "confirmation_required": bool(active_proposals),
            "pending_proposals": active_proposals,
            "proposed_evidence": active_proposals,
            "mapped_initial_evidence": mapped_initial,
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "nlp_preview": nlp_out,
            "clarification_requests": pending_clars,
            "research_disclaimer": RESEARCH_DISCLAIMER,
        }

    def _apply_atomic_nl_updates(
        self,
        session_id: str,
        sess: dict[str, Any],
        updates: list[tuple[str, str, Any, bool]],
        free_text_note: str | None,
        new_clarifications: list[dict[str, Any]],
        asked_clar_keys_add: list[str],
        clear_clar_id: str | None,
        increment_q: int,
        req_hash: str,
        idempotency_key: str | None,
        extra_response: dict[str, Any] | None = None,
        updated_proposals: list[dict[str, Any]] | None = None,
        audit_entries: list[dict[str, Any]] | None = None,
        safety_observed_extra: dict[str, dict[str, Any]] | None = None,
        obs_meta_by_eid: dict[str, dict[str, Any]] | None = None,
        updated_spatial_obs: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Validate ALL observations upfront & commit entire state update in ONE atomic SQLite write."""
        cur_state = AssessmentState(sess["state"])
        rev = sess["revision"]
        payload = json.loads(json.dumps(sess["payload"]))  # deep copy so aborted update never mutates memory!
        observed = payload["observed_answers"]

        for eid, pst, val, _ in updates:
            self._validate_ddxplus_observation(eid, pst, val)

        self._assert_transition(cur_state, AssessmentState.PROCESSING_ANSWER)
        for eid, pst, val, _ in updates:
            entry_obj: dict[str, Any] = {"presence_status": pst, "value": val}
            if obs_meta_by_eid and eid in obs_meta_by_eid:
                for mk, mv in obs_meta_by_eid[eid].items():
                    if mv is not None and mk not in ("presence_status", "value"):
                        entry_obj[mk] = mv
            observed[eid] = entry_obj

        if updated_proposals is not None:
            payload["pending_proposals"] = updated_proposals
        if updated_spatial_obs is not None:
            payload["spatial_observations"] = updated_spatial_obs
        if audit_entries:
            alog = list(payload.get("proposal_audit_log") or [])
            alog.extend(audit_entries)
            payload["proposal_audit_log"] = alog

        if free_text_note:
            payload["free_texts"].append(free_text_note)

        # Full exact log-posterior recompute guarantees consistency across corrections + multi-evidence turns
        lp = self._initial_log_posterior(payload["age"], payload["sex"], observed)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)
        q_asked = int(payload["questions_asked"]) + increment_q

        safety_observed = {**(safety_observed_extra or {}), **observed}
        try:
            safety_res = self.safety.screen(
                free_text_inputs=payload["free_texts"],
                observed_answers=safety_observed,
                posterior_probs=probs,
                mapped_initial_confidence=1.0,
                min_likelihood_ratio_support=float(np.max(lp)),
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed, payload["age"], payload["sex"])
        cand_q = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)
        stop_dec = evaluate_stopping_criteria(
            posterior_probs=probs,
            questions_asked=q_asked,
            max_questions=int(payload["max_questions"]),
            best_eig=cand_q.expected_information_gain if cand_q else None,
            min_eig_threshold=self.settings.min_eig_threshold,
            abstain_confidence_threshold=self.settings.confidence_abstention_threshold,
            abstain_entropy_threshold=self.settings.entropy_abstention_threshold,
            safety_escalation_triggered=safety_res.escalation_required,
        )

        self._assert_transition(AssessmentState.PROCESSING_ANSWER, AssessmentState.SAFETY_SCREENING)
        next_q = None
        if stop_dec.should_stop:
            target_state = AssessmentState.ESCALATION_REQUIRED if safety_res.escalation_required else (
                AssessmentState.INSUFFICIENT_EVIDENCE if stop_dec.abstain else AssessmentState.ASSESSMENT_COMPLETE
            )
            stopping_reason = stop_dec.reason
        else:
            target_state = AssessmentState.QUESTION_PENDING
            stopping_reason = None
            next_q = self._format_question(cand_q)
            if next_q:
                payload["question_history"].append(
                    {"step": q_asked + 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]}
                )
        self._assert_transition(AssessmentState.SAFETY_SCREENING, target_state)

        existing_clars = [c for c in (payload.get("pending_clarifications") or []) if c.get("clarification_id") != clear_clar_id]
        existing_clars.extend(new_clarifications)
        asked_set = list(dict.fromkeys(list(payload.get("asked_clarification_keys") or []) + asked_clar_keys_add))

        payload["log_posterior"] = lp.tolist()
        payload["questions_asked"] = q_asked
        payload["pending_question"] = next_q
        payload["stopping_reason"] = stopping_reason
        payload["abstained"] = stop_dec.abstain
        payload["safety_screen"] = asdict(safety_res)
        payload["pending_clarifications"] = existing_clars
        payload["asked_clarification_keys"] = asked_set

        resp = {
            "session_id": session_id,
            "state": target_state,
            "revision": rev + 1,
            "questions_asked": q_asked,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "stopping_reason": stopping_reason,
            "clarification_requests": existing_clars,
            "idempotent_replay": False,
            **(extra_response or {}),
        }
        upd = self.sessions.atomic_update(
            session_id=session_id,
            expected_revision=rev,
            new_state=target_state.value,
            new_payload=payload,
            idempotency_key=idempotency_key,
            idempotent_response={**resp, "state": target_state.value},
            request_hash=req_hash,
        )
        resp["revision"] = upd["revision"]
        return resp

    def submit_answer_nl(
        self,
        session_id: str,
        session_token: str,
        user_text: str,
        preview_only: bool = False,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
        confirmation_mode: str = "confirm_first",
    ) -> dict[str, Any]:
        if confirmation_mode != "confirm_first":
            raise ValidationInputError("POLICY_C_CONFIRMATION_FIRST is mandatory; alternative confirmation_mode bypasses are prohibited.")
        sess = self.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(
            json.dumps({"user_text": user_text, "preview_only": bool(preview_only), "confirmation_mode": "confirm_first"}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if idempotency_key and not preview_only:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached

        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES and not preview_only:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        if expected_revision is not None and expected_revision != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        payload = sess["payload"]
        pending_q = payload.get("pending_question")
        asked_keys = set(payload.get("asked_clarification_keys") or [])
        nlp_out = self.nlp_pipeline.analyze(user_text, active_question=pending_q, asked_clarifications=asked_keys)

        ans_p = nlp_out.get("answer_parse") or {}
        proposed: list[tuple[str, str, Any, bool]] = []
        seen_eids: set[str] = set()
        if pending_q and ans_p.get("presence_status"):
            peid = pending_q["evidence_id"]
            proposed.append((peid, ans_p["presence_status"], ans_p.get("value"), bool(ans_p.get("is_correction", False))))
            seen_eids.add(peid)

        for upd in nlp_out.get("accepted_evidence", []):
            eid = upd["evidence_id"]
            if eid not in seen_eids:
                proposed.append((eid, upd["presence_status"], upd.get("value"), bool(ans_p.get("is_correction", False))))
                seen_eids.add(eid)

        if preview_only:
            return {
                "session_id": session_id,
                "preview_only": True,
                "revision": sess["revision"],
                "confirmation_policy": "POLICY_C_CONFIRMATION_FIRST",
                "proposed_updates": [{"evidence_id": e, "presence_status": s, "value": v, "is_correction": c} for e, s, v, c in proposed],
                "nlp_preview": nlp_out,
            }

        new_clars = list(nlp_out.get("clarification_requests") or [])
        next_rev = sess["revision"] + 1
        existing_props = json.loads(json.dumps(payload.get("pending_proposals") or []))
        self._expire_stale_proposals(existing_props)

        new_proposals = self._build_proposals_from_nlp(session_id, next_rev, nlp_out, active_question=pending_q)
        new_eids = {p["evidence_id"] for p in new_proposals}
        # Supersede prior unconfirmed proposals targeting the same evidence_id cleanly
        for ep in existing_props:
            if ep.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED") and ep.get("evidence_id") in new_eids:
                ep["status"] = "SUPERSEDED"

        # Policy C (Confirmation-First MANDATORY): Stage proposals atomically, run SafetyScreener, ZERO Bayesian state mutation!
        existing_props.extend(new_proposals)
        active_props = [p for p in existing_props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        proposed_safety_map = {e: {"presence_status": s, "value": v} for e, s, v, _ in proposed}
        return self._apply_atomic_nl_updates(
            session_id=session_id,
            sess=sess,
            updates=[],
            free_text_note=user_text,
            new_clarifications=new_clars,
            asked_clar_keys_add=[f"{c['reason']}:{c['trigger_text'].lower()}" for c in new_clars],
            clear_clar_id=None,
            increment_q=0,
            req_hash=req_hash,
            idempotency_key=idempotency_key,
            updated_proposals=existing_props,
            safety_observed_extra=proposed_safety_map,
            extra_response={
                "nlp_preview": nlp_out,
                "committed_count": 0,
                "confirmation_policy": "POLICY_C_CONFIRMATION_FIRST",
                "confirmation_required": bool(active_props),
                "pending_proposals": active_props,
                "proposed_evidence": new_proposals,
            },
        )

    def clarify_observation(
        self,
        session_id: str,
        session_token: str,
        clarification_id: str,
        presence_status: str = "PRESENT",
        evidence_id: str | None = None,
        selected_concept_id: str | None = None,
        value: Any = None,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(
            json.dumps({"clarification_id": clarification_id, "presence_status": presence_status, "evidence_id": evidence_id, "selected_concept_id": selected_concept_id, "value": value}, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        if idempotency_key:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached
        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        if expected_revision is not None and expected_revision != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        payload = sess["payload"]
        matching = [c for c in (payload.get("pending_clarifications") or []) if c.get("clarification_id") == clarification_id]
        if not matching:
            raise ValidationInputError(f"Clarification '{clarification_id}' does not exist or already resolved in this session.")

        target_clar = matching[0]
        asked_key = f"{target_clar.get('reason','')}:{target_clar.get('trigger_text','').lower()}"

        resolved_eid = evidence_id
        resolved_val = value
        if resolved_eid is None and selected_concept_id and selected_concept_id in CANONICAL_TO_DDXPLUS:
            resolved_eid, def_val = CANONICAL_TO_DDXPLUS[selected_concept_id]
            resolved_val = resolved_val or def_val

        # Restrict clarification resolution strictly to candidates anchored to this clarification
        allowed_cands = list(target_clar.get("candidate_concepts") or [])
        allowed_cids = {str(c.get("canonical_id")) for c in allowed_cands if isinstance(c, dict) and c.get("canonical_id")}
        allowed_eids = {str(c.get("backend_evidence_id")) for c in allowed_cands if isinstance(c, dict) and c.get("backend_evidence_id")}
        for cid_a in list(allowed_cids):
            if cid_a in CANONICAL_TO_DDXPLUS:
                allowed_eids.add(CANONICAL_TO_DDXPLUS[cid_a][0])
        if allowed_eids and resolved_eid and resolved_eid.strip() not in allowed_eids:
            raise ValidationInputError(f"Clarification '{clarification_id}' cannot substitute unrelated evidence '{resolved_eid}'.")
        if allowed_cids and selected_concept_id and selected_concept_id not in allowed_cids:
            raise ValidationInputError(f"Clarification '{clarification_id}' cannot select unrelated concept '{selected_concept_id}'.")

        existing_props = json.loads(json.dumps(payload.get("pending_proposals") or []))
        new_proposals: list[dict[str, Any]] = []
        if resolved_eid:
            reid = resolved_eid.strip()
            rpst = presence_status.upper()
            self._validate_ddxplus_observation(reid, rpst, resolved_val)
            from datetime import datetime, timedelta, timezone
            now_dt = datetime.now(timezone.utc)
            now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            exp_iso = (now_dt + timedelta(seconds=900)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for ep in existing_props:
                if ep.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED") and ep.get("evidence_id") == reid:
                    ep["status"] = "SUPERSEDED"
            new_prop = self._finalize_server_proposal({
                "proposal_id": f"prop_r{sess['revision'] + 1}_{reid}_clar1_{secrets.token_hex(6)}",
                "session_id": session_id,
                "assessment_id": session_id,
                "conversation_id": session_id,
                "session_revision": sess["revision"] + 1,
                "proposal_version": "5.0-e-r",
                "canonical_concept_id": selected_concept_id or reid,
                "evidence_id": reid,
                "original_span": {"text": target_clar.get("trigger_text", ""), "clarification_id": clarification_id},
                "source_observation_ref": {"clarification_id": clarification_id, "trigger_text": target_clar.get("trigger_text", "")},
                "proposed_assertion": rpst,
                "proposed_value": resolved_val,
                "clinical_attributes": {"temporality": "CURRENT", "experiencer": "PATIENT", "from_clarification": True},
                "confidence": {"overall": 0.90},
                "mapping_confidence": 0.95,
                "model_version": {},
                "provenance": {"source_dataset": "clarification_resolution", "extraction_method": "user_clarification_staged", "license_tier": payload.get("license_profile", "unrestricted")},
                "ambiguity_status": "NONE",
                "validation_status": "VALIDATED_PENDING_CONFIRMATION",
                "status": "AWAITING_CONFIRMATION",
                "created_at": now_iso,
                "expires_at": exp_iso,
            })
            existing_props.append(new_prop)
            new_proposals.append(new_prop)

        active_props = [p for p in existing_props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        return self._apply_atomic_nl_updates(
            session_id=session_id,
            sess=sess,
            updates=[],
            free_text_note=None,
            new_clarifications=[],
            asked_clar_keys_add=[asked_key],
            clear_clar_id=clarification_id,
            increment_q=0,
            req_hash=req_hash,
            idempotency_key=idempotency_key,
            updated_proposals=existing_props,
            extra_response={
                "resolved_clarification_id": clarification_id,
                "resolved_evidence_id": resolved_eid,
                "committed_count": 0,
                "confirmation_policy": "POLICY_C_CONFIRMATION_FIRST",
                "confirmation_required": bool(active_props),
                "pending_proposals": active_props,
                "proposed_evidence": new_proposals,
            },
        )

    def confirm_evidence_batch(
        self,
        session_id: str,
        session_token: str,
        items: list[dict[str, Any]],
        batch_action: str = "PROCESS_ITEMS",
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(
            json.dumps({"items": items, "batch_action": batch_action}, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        if idempotency_key:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached
        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        if expected_revision is not None and expected_revision != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        from datetime import datetime, timedelta, timezone
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        exp_iso = (now_dt + timedelta(seconds=900)).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload = sess["payload"]
        props = json.loads(json.dumps(payload.get("pending_proposals") or []))
        prop_by_id = {p["proposal_id"]: p for p in props}
        observed_cur = dict(payload.get("observed_answers") or {})

        updates: list[tuple[str, str, Any, bool]] = []
        audit_entries: list[dict[str, Any]] = []
        new_staged_corrections: list[dict[str, Any]] = []
        rejected_count = 0
        corrected_staged_count = 0

        if batch_action == "CONFIRM_ALL":
            if items:
                raise ValidationInputError("CONFIRM_ALL batch_action cannot be combined with explicit items.")
            for p in props:
                if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED"):
                    self._verify_server_proposal(p, session_id, now_iso)
                    eid = str(p["evidence_id"]).strip()
                    pst = str(p["proposed_assertion"]).upper()
                    val = p.get("proposed_value")
                    self._validate_ddxplus_observation(eid, pst, val)
                    is_corr = bool(p.get("is_correction_proposal", False))
                    p["status"] = "CONFIRMED"
                    updates.append((eid, pst, val, is_corr))
                    audit_entries.append({
                        "proposal_id": p["proposal_id"],
                        "evidence_id": eid,
                        "action": "CONFIRM_ALL",
                        "final_assertion": pst,
                        "is_correction_confirmed": is_corr,
                        "supersedes_proposal_id": p.get("supersedes_proposal_id"),
                        "timestamp": now_iso,
                    })
        elif batch_action == "REJECT_ALL":
            if items:
                raise ValidationInputError("REJECT_ALL batch_action cannot be combined with explicit items.")
            for p in props:
                if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED"):
                    self._verify_server_proposal(p, session_id, now_iso)
                    p["status"] = "REJECTED"
                    rejected_count += 1
                    audit_entries.append({"proposal_id": p["proposal_id"], "evidence_id": p["evidence_id"], "action": "REJECT_ALL", "timestamp": now_iso})
        else:
            if not items:
                raise ValidationInputError("At least one item is required for PROCESS_ITEMS.")
            seen_batch_pids: set[str] = set()
            for idx_it, it in enumerate(items, 1):
                if not isinstance(it, dict):
                    raise ValidationInputError("Confirmation item must be a JSON object.")
                act = str(it.get("action") or "").upper()
                if act not in ("CONFIRM", "REJECT", "CORRECT"):
                    raise ValidationInputError(f"Unsupported or missing confirmation action '{it.get('action')}'. Explicit action CONFIRM, REJECT, or CORRECT is required.")

                if act == "CONFIRM":
                    forbidden = set(it.keys()) - {"proposal_id", "action"}
                    if forbidden:
                        raise ValidationInputError(f"CONFIRM forbids immutable override fields: {sorted(forbidden)}. Use action='CORRECT' to stage a replacement.")
                    pid = it.get("proposal_id")
                    if not pid or pid not in prop_by_id:
                        raise ValidationInputError(f"Unknown proposal_id '{pid}'.")
                    if pid in seen_batch_pids:
                        raise ValidationInputError(f"Duplicate proposal_id '{pid}' in batch.")
                    seen_batch_pids.add(pid)
                    matched_p = prop_by_id[pid]
                    self._verify_server_proposal(matched_p, session_id, now_iso)
                    eid_raw = str(matched_p["evidence_id"]).strip()
                    pst_raw = str(matched_p["proposed_assertion"]).upper()
                    val_raw = matched_p.get("proposed_value")
                    self._validate_ddxplus_observation(eid_raw, pst_raw, val_raw)
                    is_corr = bool(matched_p.get("is_correction_proposal", False))
                    matched_p["status"] = "CONFIRMED"
                    updates.append((eid_raw, pst_raw, val_raw, is_corr))
                    audit_entries.append({
                        "proposal_id": pid,
                        "evidence_id": eid_raw,
                        "action": "CONFIRM",
                        "proposed_assertion": pst_raw,
                        "final_assertion": pst_raw,
                        "is_correction_confirmed": is_corr,
                        "supersedes_proposal_id": matched_p.get("supersedes_proposal_id"),
                        "timestamp": now_iso,
                    })
                elif act == "REJECT":
                    forbidden = set(it.keys()) - {"proposal_id", "action", "reason"}
                    if forbidden:
                        raise ValidationInputError(f"REJECT forbids unexpected fields: {sorted(forbidden)}.")
                    pid = it.get("proposal_id")
                    if not pid or pid not in prop_by_id:
                        raise ValidationInputError(f"Unknown proposal_id '{pid}'.")
                    if pid in seen_batch_pids:
                        raise ValidationInputError(f"Duplicate proposal_id '{pid}' in batch.")
                    seen_batch_pids.add(pid)
                    matched_p = prop_by_id[pid]
                    self._verify_server_proposal(matched_p, session_id, now_iso)
                    matched_p["status"] = "REJECTED"
                    rejected_count += 1
                    audit_entries.append({"proposal_id": pid, "evidence_id": matched_p["evidence_id"], "action": "REJECT", "reason": it.get("reason"), "timestamp": now_iso})
                else:  # act == "CORRECT" -> Stage NEW server-owned corrected proposal requiring explicit confirmation!
                    forbidden = set(it.keys()) - {"proposal_id", "evidence_id", "action", "presence_status", "value", "reason"}
                    if forbidden:
                        raise ValidationInputError(f"CORRECT forbids unexpected fields: {sorted(forbidden)}.")
                    pid = it.get("proposal_id")
                    eid_req = str(it.get("evidence_id") or "").strip() or None
                    pst_new = str(it.get("presence_status") or "").upper()
                    val_new = it.get("value")
                    if not pst_new:
                        raise ValidationInputError("CORRECT requires presence_status.")

                    sup_pid: str | None = None
                    if pid:
                        if pid not in prop_by_id:
                            raise ValidationInputError(f"Unknown proposal_id '{pid}'.")
                        if pid in seen_batch_pids:
                            raise ValidationInputError(f"Duplicate proposal_id '{pid}' in batch.")
                        seen_batch_pids.add(pid)
                        matched_p = prop_by_id[pid]
                        self._verify_server_proposal(matched_p, session_id, now_iso)
                        if eid_req and eid_req != matched_p["evidence_id"]:
                            raise ValidationInputError(f"CORRECT target evidence_id '{eid_req}' mismatches proposal '{pid}' evidence_id '{matched_p['evidence_id']}'.")
                        eid_target = str(matched_p["evidence_id"]).strip()
                        matched_p["status"] = "SUPERSEDED_BY_CORRECTION"
                        sup_pid = pid
                    elif eid_req:
                        # Must reference an existing confirmed observation or prior proposal (never unproposed arbitrary symptom)
                        if eid_req not in observed_cur and not any(p.get("evidence_id") == eid_req for p in props):
                            raise ValidationInputError(f"Cannot CORRECT unreferenced evidence_id '{eid_req}'.")
                        eid_target = eid_req
                    else:
                        raise ValidationInputError("CORRECT requires proposal_id or existing evidence_id.")

                    self._validate_ddxplus_observation(eid_target, pst_new, val_new)
                    new_pid = f"prop_r{sess['revision'] + 1}_{eid_target}_corr{idx_it}_{secrets.token_hex(6)}"
                    corr_prop = self._finalize_server_proposal({
                        "proposal_id": new_pid,
                        "session_id": session_id,
                        "assessment_id": session_id,
                        "conversation_id": session_id,
                        "session_revision": sess["revision"] + 1,
                        "proposal_version": "5.0-e-r",
                        "canonical_concept_id": eid_target,
                        "evidence_id": eid_target,
                        "original_span": {"text": it.get("reason") or f"User correction for {eid_target}", "start": 0, "end": 0},
                        "source_observation_ref": {"supersedes_proposal_id": sup_pid, "supersedes_evidence_id": eid_target},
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
                        "supersedes_evidence_id": eid_target,
                        "created_at": now_iso,
                        "expires_at": exp_iso,
                    })
                    props.append(corr_prop)
                    new_staged_corrections.append(corr_prop)
                    corrected_staged_count += 1
                    audit_entries.append({
                        "proposal_id": new_pid,
                        "supersedes_proposal_id": sup_pid,
                        "evidence_id": eid_target,
                        "action": "CORRECT_PROPOSED",
                        "final_assertion": pst_new,
                        "timestamp": now_iso,
                    })

        active_props = [p for p in props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
        pending_q = payload.get("pending_question")
        inc_q = 1 if (pending_q and any(e == pending_q["evidence_id"] for e, _, _, _ in updates)) else 0

        # Preserve clinical/spatial metadata on newly confirmed observations and sync spatial_observations statuses
        obs_meta_by_eid: dict[str, dict[str, Any]] = {}
        prop_status_by_id = {p["proposal_id"]: p.get("status") for p in props}
        for p in props:
            if p.get("status") == "CONFIRMED":
                eid_p = str(p["evidence_id"]).strip()
                if any(u[0] == eid_p for u in updates):
                    attrs = p.get("clinical_attributes") if isinstance(p.get("clinical_attributes"), dict) else {}
                    prov = p.get("provenance") if isinstance(p.get("provenance"), dict) else {}
                    is_bm = prov.get("source_dataset") == "body_map_spatial" or bool(attrs.get("spatial_observation_id"))
                    obs_meta_by_eid[eid_p] = {
                        "provenance": "body_map" if is_bm else str(prov.get("source_dataset") or "confirmed_proposal"),
                        "anatomical_location": attrs.get("anatomical_location"),
                        "laterality": attrs.get("laterality"),
                        "severity": attrs.get("severity"),
                        "duration": attrs.get("duration"),
                        "onset": attrs.get("onset"),
                        "frequency": attrs.get("frequency"),
                        "region_id": attrs.get("region_id"),
                        "spatial_observation_id": attrs.get("spatial_observation_id"),
                        "canonical_symptom_id": p.get("canonical_concept_id"),
                        "source_text": (p.get("original_span") or {}).get("text"),
                        "mapping_reliability": float(p.get("mapping_confidence", 1.0)),
                    }

        spatial_obs = json.loads(json.dumps(payload.get("spatial_observations") or []))
        for so in spatial_obs:
            if so.get("confirmation_status") == "UNSUPPORTED":
                continue
            pids = list(so.get("proposal_ids") or [])
            if not pids:
                continue
            sts = [prop_status_by_id.get(pid, "") for pid in pids]
            if sts and all(s == "CONFIRMED" for s in sts):
                so["confirmation_status"] = "CONFIRMED"
                so["updated_at"] = now_iso
            elif sts and all(s == "REJECTED" for s in sts):
                so["confirmation_status"] = "REJECTED"
                so["updated_at"] = now_iso
            elif any(s in ("SUPERSEDED", "SUPERSEDED_BY_CORRECTION") for s in sts) and not any(s in ("AWAITING_CONFIRMATION", "PROPOSED") for s in sts):
                if any(s == "CONFIRMED" for s in sts):
                    so["confirmation_status"] = "CONFIRMED"
                else:
                    so["confirmation_status"] = "SUPERSEDED"
                so["updated_at"] = now_iso

        return self._apply_atomic_nl_updates(
            session_id=session_id,
            sess=sess,
            updates=updates,
            free_text_note=None,
            new_clarifications=[],
            asked_clar_keys_add=[],
            clear_clar_id=None,
            increment_q=inc_q,
            req_hash=req_hash,
            idempotency_key=idempotency_key,
            updated_proposals=props,
            audit_entries=audit_entries,
            obs_meta_by_eid=obs_meta_by_eid,
            updated_spatial_obs=spatial_obs,
            extra_response={
                "confirmed_items_count": len(updates),
                "rejected_items_count": rejected_count,
                "corrected_items_count": corrected_staged_count,
                "correction_confirmation_required": bool(new_staged_corrections),
                "staged_correction_proposals": new_staged_corrections,
                "pending_proposals": active_props,
                "spatial_observations": spatial_obs,
            },
        )

    # --- V6.0-B Interactive 3D Anatomy & Spatial Localization Methods ---

    def get_anatomy_regions(self) -> dict[str, Any]:
        from backend.app.anatomy.registry import ANATOMY_LAYERS, SUPPORTED_SYMPTOM_TYPES, build_region_registry
        reg = build_region_registry()
        items = [spec.to_dict() for spec in reg.values()]
        sup_n = sum(1 for r in items if r["backend_mapping_status"] == "SUPPORTED")
        part_n = sum(1 for r in items if r["backend_mapping_status"] == "PARTIAL_BROADER")
        unsup_n = sum(1 for r in items if r["backend_mapping_status"] == "UNSUPPORTED")
        return {
            "region_count": len(items),
            "supported_count": sup_n,
            "partial_count": part_n,
            "unsupported_count": unsup_n,
            "supported_symptom_types": list(SUPPORTED_SYMPTOM_TYPES),
            "layers": ANATOMY_LAYERS,
            "regions": items,
            "ontology_provenance": "UBERON (nlp/data/terminology/anatomy_lexicon.parquet) + FMA (BodyParts3D) + DDXPlus E_*/V_*",
        }

    def observe_anatomy(
        self,
        session_id: str,
        session_token: str,
        req_data: dict[str, Any],
    ) -> dict[str, Any]:
        from datetime import datetime, timedelta, timezone
        from backend.app.anatomy.mapper import resolve_spatial_observation

        sess = self.sessions.get_session(session_id, session_token)
        hash_body = {k: v for k, v in req_data.items() if k not in ("expected_revision", "idempotency_key")}
        req_hash = hashlib.sha256(json.dumps(hash_body, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        idk = req_data.get("idempotency_key")
        if idk:
            cached = self.sessions.check_idempotency(session_id, idk, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached

        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        exp_rev = req_data.get("expected_revision")
        if exp_rev is not None and exp_rev != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(exp_rev)

        payload = json.loads(json.dumps(sess["payload"]))
        observed = payload.get("observed_answers") or {}
        existing_props = list(payload.get("pending_proposals") or [])
        self._expire_stale_proposals(existing_props)
        spatial_obs_list = list(payload.get("spatial_observations") or [])

        res = resolve_spatial_observation(
            region_id=str(req_data["region_id"]),
            symptom_type=str(req_data["symptom_type"]),
            presence_status=str(req_data.get("presence_status") or "PRESENT"),
            requested_laterality=req_data.get("laterality"),
            requested_orientation=req_data.get("surface_orientation"),
            severity=req_data.get("severity"),
            duration=req_data.get("duration"),
            onset=req_data.get("onset"),
            radiation_region_id=req_data.get("radiation_region_id"),
            selected_structure_id=req_data.get("selected_structure_id"),
            layer=str(req_data.get("layer") or "surface"),
            observed_answers=observed,
            existing_spatial_obs=spatial_obs_list,
            evidence_questions=self.evidence_questions,
        )

        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        exp_iso = (now_dt + timedelta(seconds=900)).strftime("%Y-%m-%dT%H:%M:%SZ")
        next_rev = sess["revision"] + 1
        so_id = f"anat_r{next_rev}_{res.region.region_id}_{secrets.token_hex(4)}"

        new_proposals: list[dict[str, Any]] = []
        new_eids: set[str] = set()
        for idx_c, cand in enumerate(res.candidates, 1):
            self._validate_ddxplus_observation(cand.evidence_id, cand.presence_status, cand.value)
            new_eids.add(cand.evidence_id)
            pid = f"prop_r{next_rev}_{cand.evidence_id}_anat{idx_c}_{secrets.token_hex(5)}"
            prop = self._finalize_server_proposal({
                "proposal_id": pid,
                "session_id": session_id,
                "assessment_id": session_id,
                "conversation_id": session_id if payload.get("conversation") else None,
                "session_revision": next_rev,
                "proposal_version": "6.0-b",
                "canonical_concept_id": cand.canonical_concept_id,
                "evidence_id": cand.evidence_id,
                "original_span": {"text": cand.trigger_text, "start": 0, "end": len(cand.trigger_text)},
                "source_observation_ref": {"spatial_observation_id": so_id, "region_id": res.region.region_id, "layer": req_data.get("layer", "surface")},
                "proposed_assertion": cand.presence_status,
                "proposed_value": cand.value,
                "clinical_attributes": {
                    "temporality": "CURRENT",
                    "experiencer": "PATIENT",
                    "region_id": res.region.region_id,
                    "anatomical_location": res.region.display_name,
                    "laterality": res.resolved_laterality,
                    "surface_orientation": res.resolved_orientation,
                    "severity": str(req_data["severity"]) if req_data.get("severity") is not None else None,
                    "duration": req_data.get("duration"),
                    "onset": req_data.get("onset"),
                    "frequency": req_data.get("frequency"),
                    "spatial_observation_id": so_id,
                },
                "confidence": {"overall": cand.mapping_confidence, "evidence_mapping": cand.mapping_confidence},
                "mapping_confidence": cand.mapping_confidence,
                "model_version": {"anatomy_registry": "v6.0-b", "ontology": "UBERON+FMA"},
                "provenance": {
                    "source_dataset": "body_map_spatial",
                    "extraction_method": "interactive_3d_body_map",
                    "region_id": res.region.region_id,
                    "ontology_concept_id": res.region.ontology_concept_id,
                    "mapping_type": cand.mapping_type,
                    "license_tier": payload.get("license_profile", "unrestricted"),
                },
                "ambiguity_status": "CONFLICT_CHECK" if res.contradiction_warning else "NONE",
                "validation_status": "VALIDATED_PENDING_CONFIRMATION",
                "status": "AWAITING_CONFIRMATION",
                "is_correction_proposal": False,
                "created_at": now_iso,
                "expires_at": exp_iso,
            })
            new_proposals.append(prop)

        # Supersede matching prior unconfirmed proposals targeting the same evidence_id
        if new_eids:
            for ep in existing_props:
                if ep.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED") and ep.get("evidence_id") in new_eids:
                    ep["status"] = "SUPERSEDED"
                    so_ref = (ep.get("clinical_attributes") or {}).get("spatial_observation_id")
                    if so_ref:
                        for old_so in spatial_obs_list:
                            if old_so.get("spatial_observation_id") == so_ref and old_so.get("confirmation_status") == "PENDING_CONFIRMATION":
                                old_so["confirmation_status"] = "SUPERSEDED"
                                old_so["updated_at"] = now_iso

        existing_props.extend(new_proposals)
        active_props = [p for p in existing_props if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]

        conf_status = "UNSUPPORTED" if res.mapping_status == "UNSUPPORTED" else ("CONFIRMED" if res.duplicate_suppressed else "PENDING_CONFIRMATION")
        so_record = {
            "spatial_observation_id": so_id,
            "region_id": res.region.region_id,
            "display_name": res.region.display_name,
            "anatomical_system": res.region.anatomical_system,
            "layer": str(req_data.get("layer") or "surface"),
            "selected_structure_id": req_data.get("selected_structure_id"),
            "laterality": res.resolved_laterality,
            "surface_orientation": res.resolved_orientation,
            "symptom_type": str(req_data["symptom_type"]),
            "presence_status": str(req_data.get("presence_status") or "PRESENT"),
            "severity": req_data.get("severity"),
            "duration": req_data.get("duration"),
            "onset": req_data.get("onset"),
            "frequency": req_data.get("frequency"),
            "radiation_region_id": req_data.get("radiation_region_id"),
            "ontology_source": res.region.ontology_source,
            "ontology_concept_id": res.region.ontology_concept_id,
            "ontology_label": res.region.ontology_label,
            "mapping_type": res.region.mapping_type,
            "mapping_status": res.mapping_status,
            "confirmation_status": conf_status,
            "mapped_evidence_ids": [c.evidence_id for c in res.candidates],
            "mapped_location_token": res.location_token,
            "contradiction_warning": res.contradiction_warning,
            "duplicate_suppressed": res.duplicate_suppressed,
            "unsupported_reason": res.unsupported_reason,
            "proposal_ids": [p["proposal_id"] for p in new_proposals],
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        spatial_obs_list.append(so_record)

        # Keep conversation metadata synchronized if session uses ConversationEngine
        if isinstance(payload.get("conversation"), dict):
            conv_m = payload["conversation"]
            if new_proposals:
                conv_m["dialogue_state"] = "AWAITING_EVIDENCE_CONFIRMATION"
            if res.mapping_status == "UNSUPPORTED":
                uns_list = list(conv_m.get("unsupported_concepts") or [])
                uns_list.append({"term": res.region.display_name, "region_id": res.region.region_id, "symptom_type": req_data["symptom_type"], "timestamp": now_iso})
                conv_m["unsupported_concepts"] = uns_list

        # Evaluate safety screen cleanly (with safety cues + proposed evidence) without mutating observed_answers
        safety_observed = dict(observed)
        for c in res.candidates:
            safety_observed[c.evidence_id] = {"presence_status": c.presence_status, "value": c.value}
        free_texts_safety = list(payload.get("free_texts") or []) + list(res.safety_text_cues)
        lp = np.asarray(payload["log_posterior"], dtype=np.float64)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)
        try:
            safety_res = self.safety.screen(
                free_text_inputs=free_texts_safety,
                observed_answers=safety_observed,
                posterior_probs=probs,
                mapped_initial_confidence=1.0,
                min_likelihood_ratio_support=float(np.max(lp)),
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        payload["pending_proposals"] = existing_props
        payload["spatial_observations"] = spatial_obs_list
        existing_clars = list(payload.get("pending_clarifications") or []) + list(res.clarifications)
        payload["pending_clarifications"] = existing_clars
        payload["safety_screen"] = asdict(safety_res)

        if safety_res.escalation_required:
            doctor_cue = "Urgent symptom pattern detected on Body Map localization — safety escalation active. Please confirm or review emergency guidance."
        elif res.mapping_status == "UNSUPPORTED":
            doctor_cue = f"Noted '{res.region.display_name}' ({req_data['symptom_type']}). Preserved as a spatial clinical note without unsupported diagnostic mapping."
        elif res.duplicate_suppressed:
            doctor_cue = f"'{res.region.display_name}' ({req_data['symptom_type']}) matches an already-confirmed observation."
        else:
            doctor_cue = f"Localized {str(req_data['symptom_type']).replace('_', ' ')} at {res.region.display_name} ({res.resolved_laterality.lower()}). Please review and confirm this proposed finding."

        resp_payload = {
            "session_id": session_id,
            "state": cur_state.value,
            "revision": next_rev,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "safety_screen": asdict(safety_res),
            "spatial_observation": so_record,
            "pending_proposals": active_props,
            "proposed_evidence": new_proposals,
            "spatial_observations": spatial_obs_list,
            "unsupported_observations": [s for s in spatial_obs_list if s.get("confirmation_status") == "UNSUPPORTED"],
            "clarification_requests": existing_clars,
            "requires_confirmation": bool(active_props),
            "confirmation_policy": "POLICY_C_CONFIRMATION_FIRST",
            "duplicate_suppressed": res.duplicate_suppressed,
            "doctor_cue": doctor_cue,
            "research_disclaimer": RESEARCH_DISCLAIMER,
            "idempotent_replay": False,
        }
        upd = self.sessions.atomic_update(
            session_id=session_id,
            expected_revision=sess["revision"],
            new_state=cur_state.value,
            new_payload=payload,
            idempotency_key=idk,
            idempotent_response=resp_payload,
            request_hash=req_hash,
        )
        resp_payload["revision"] = upd["revision"]
        return resp_payload

    # --- V5.0-D Multi-Engine Orchestration & Research Endpoints ---

    def get_reasoning_status(self) -> dict[str, Any]:
        coord = self.reasoning_coordinator
        return {
            "release_id": coord.cfg["release_id"],
            "default_research_mode": coord.cfg["default_research_mode"],
            "activation_policy": coord.cfg["activation_policy"],
            "registered_engines_count": len(coord.capabilities),
            "default_active_engines": [eid for eid, sp in coord.capabilities.items() if sp.activation_status == "LEGACY_DEFAULT_ACTIVE"],
            "runtime_artifacts": coord.loader.status_summary(),
            "association_readiness": self.get_association_readiness(),
            "offline_only": True,
        }

    def get_association_readiness(self) -> dict[str, Any]:
        return dict(self._assoc_readiness)

    def prewarm_association_async(self) -> None:
        if self._assoc_readiness.get("state") in ("WARMING", "READY"):
            return
        self._assoc_readiness = {"state": "WARMING", "warmed_bundles": [], "last_error": None}
        import threading
        def _run() -> None:
            try:
                warmed: list[str] = []
                prof = "research_only" if self.settings.nlp_license_profile == "research_only" else "unrestricted"
                self.reasoning_coordinator.loader.get_association_engine(prof, 1)
                warmed.append(f"{prof}_cohort_1")
                self.reasoning_coordinator.loader.get_association_engine(prof, 4)
                warmed.append(f"{prof}_cohort_4")
                self._assoc_readiness = {"state": "READY", "warmed_bundles": warmed, "last_error": None}
            except Exception as exc:
                self._assoc_readiness = {"state": "FAILED", "warmed_bundles": [], "last_error": type(exc).__name__}
        threading.Thread(target=_run, daemon=True, name="sympakin-assoc-prewarm").start()

    def get_reasoning_capabilities(self) -> dict[str, Any]:
        coord = self.reasoning_coordinator
        return {eid: sp.model_dump(mode="json") for eid, sp in sorted(coord.capabilities.items())}

    def get_reasoning_models(self) -> dict[str, Any]:
        coord = self.reasoning_coordinator
        return {
            "models": [sp.model_dump(mode="json") for _, sp in sorted(coord.capabilities.items())],
            "runtime_loader": coord.loader.status_summary(),
        }

    def preview_reasoning(
        self,
        age: float | None,
        sex: str | None,
        chief_complaint: str,
        observed_answers: dict[str, dict[str, Any]],
        research_mode: str = "LEGACY_BAYESIAN",
        license_profile: str = "unrestricted",
        association_cohort: int = 4,
        explicit_setting: str | None = None,
        top_k: int = 10,
    ) -> dict[str, Any]:
        payload = {
            "age": age,
            "sex": sex,
            "chief_complaint": chief_complaint,
            "free_texts": [chief_complaint] if chief_complaint else [],
            "observed_answers": observed_answers,
            "pending_proposals": [],
            "pending_clarifications": [],
            "proposal_audit_log": [],
            "question_history": [],
            "questions_asked": 0,
            "max_questions": self.settings.default_max_questions,
            "research_mode": str(getattr(research_mode, "value", research_mode)),
            "license_profile": license_profile,
            "explicit_setting": explicit_setting,
        }
        res = self.reasoning_coordinator.orchestrate(
            session_id="preview_stateless",
            session_payload=payload,
            revision=1,
            research_mode=payload["research_mode"],
            license_profile=license_profile,
            association_cohort=association_cohort,
            explicit_setting=explicit_setting,
            top_k=top_k,
        )
        return res["orchestration"].model_dump(mode="json")

    def get_session_reasoning(
        self,
        session_id: str,
        session_token: str,
        association_cohort: int | None = None,
        explicit_setting: str | None = None,
        top_k: int = 10,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        res = self.reasoning_coordinator.orchestrate(
            session_id=session_id,
            session_payload=payload,
            revision=sess["revision"],
            research_mode=payload.get("research_mode", "LEGACY_BAYESIAN"),
            license_profile=payload.get("license_profile", "unrestricted"),
            association_cohort=association_cohort,
            explicit_setting=explicit_setting if explicit_setting is not None else payload.get("explicit_setting"),
            top_k=top_k,
        )
        return res["orchestration"].model_dump(mode="json")

    def get_session_evidence_ledger(self, session_id: str, session_token: str) -> dict[str, Any]:
        from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
        sess = self.sessions.get_session(session_id, session_token)
        ledger = build_ledger_from_session_payload(session_id, sess["payload"], revision=sess["revision"], include_pending=True)
        confirmed = ledger_confirmed_only(ledger)
        return {
            "session_id": session_id,
            "revision": sess["revision"],
            "confirmed_count": len(confirmed),
            "total_ledger_records": len(ledger),
            "entries": [o.model_dump(mode="json") for o in ledger],
        }

    def get_session_research_summary(
        self,
        session_id: str,
        session_token: str,
        association_cohort: int | None = None,
        explicit_setting: str | None = None,
        top_k: int = 10,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        res = self.reasoning_coordinator.orchestrate(
            session_id=session_id,
            session_payload=payload,
            revision=sess["revision"],
            research_mode=payload.get("research_mode", "LEGACY_BAYESIAN"),
            license_profile=payload.get("license_profile", "unrestricted"),
            association_cohort=association_cohort,
            explicit_setting=explicit_setting if explicit_setting is not None else payload.get("explicit_setting"),
            top_k=top_k,
        )
        return res["summary"].model_dump(mode="json")

    def get_session_engine_explanations(
        self,
        session_id: str,
        session_token: str,
        association_cohort: int | None = None,
        explicit_setting: str | None = None,
        top_k: int = 10,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        res = self.reasoning_coordinator.orchestrate(
            session_id=session_id,
            session_payload=payload,
            revision=sess["revision"],
            research_mode=payload.get("research_mode", "LEGACY_BAYESIAN"),
            license_profile=payload.get("license_profile", "unrestricted"),
            association_cohort=association_cohort,
            explicit_setting=explicit_setting if explicit_setting is not None else payload.get("explicit_setting"),
            top_k=top_k,
        )
        orch = res["orchestration"]
        return {
            "session_id": session_id,
            "revision": sess["revision"],
            "research_mode": orch.research_mode.value,
            "explanations": orch.explanations,
            "cross_engine_analysis": orch.cross_engine_analysis,
            "organized_candidates": [c.model_dump(mode="json") for c in orch.organized_candidates],
        }

    # --- V7.0-A Offline Speech & Voice Services ---

    def _require_voice_client(self) -> VoiceWorkerClient:
        if self.voice_client is None:
            from backend.app.core.exceptions import SympAkinError
            raise SympAkinError(
                code="VOICE_UNAVAILABLE",
                message="Offline voice worker is not active; typed consultation remains available.",
                http_status=503,
            )
        return self.voice_client

    def get_voice_status(self) -> dict[str, Any]:
        if self.voice_client is None:
            return {
                "available": False,
                "status": "DISABLED_OR_UNAVAILABLE",
                "offline_only": True,
                "asr_ready": False,
                "tts_ready": False,
                "vad_ready": False,
                "text_fallback_ready": True,
            }
        try:
            h = self.voice_client.health()
            return {"available": h.get("status") in ("VOICE_READY", "VOICE_PARTIAL"), "text_fallback_ready": True, **h}
        except VoiceWorkerUnavailableError:
            return {
                "available": False,
                "status": "WORKER_UNREACHABLE",
                "offline_only": True,
                "asr_ready": False,
                "tts_ready": False,
                "vad_ready": False,
                "text_fallback_ready": True,
            }

    def get_voice_capabilities(self) -> dict[str, Any]:
        if self.voice_client is None:
            return {
                "candidate_id": "SYMPAKIN_OFFLINE_VOICE_V7_0_A_DEV",
                "offline_only": True,
                "available": False,
                "asr_models": [],
                "tts_engines": [],
                "tts_voices": [],
                "speech_rate_range": [0.75, 1.35],
                "max_audio_bytes": 10 * 1024 * 1024,
                "max_audio_seconds": 60.0,
            }
        try:
            caps = self.voice_client.capabilities()
            caps["available"] = True
            return caps
        except VoiceWorkerUnavailableError:
            return {"available": False, "offline_only": True, "asr_models": [], "tts_engines": [], "tts_voices": []}

    def transcribe_session_audio(
        self,
        session_id: str,
        session_token: str,
        audio_base64: str,
        content_type: str = "audio/wav",
        language: str = "en",
        use_medical_prompt: bool = True,
        allow_experimental: bool = False,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        # Enforce strict session ownership cleanly before processing audio
        self.sessions.get_session(session_id, session_token)
        client = self._require_voice_client()
        from backend.app.core.exceptions import SympAkinError
        try:
            tkw: dict[str, Any] = {
                "audio_base64": audio_base64,
                "content_type": content_type,
                "language": language,
                "use_medical_prompt": use_medical_prompt,
                "request_id": request_id,
            }
            if allow_experimental:
                tkw["allow_experimental"] = True
            res = client.transcribe(**tkw)
        except VoiceWorkerUnavailableError as exc:
            http_st = getattr(exc, "http_status", 503)
            err_cd = getattr(exc, "error_code", "VOICE_ASR_ERROR")
            raise SympAkinError(code=err_cd, message=str(exc), http_status=http_st) from exc

        # Read-only preliminary red-flag screening on transcript text WITHOUT mutating medical evidence (Section 37 & 38)
        safety_preview = None
        txt = str(res.get("transcript") or "").strip()
        if txt:
            scr = self.safety.screen(free_text_inputs=[txt], observed_answers={})
            if scr.escalation_required or scr.triggered_rules:
                safety_preview = {
                    "status": scr.status,
                    "escalation_required": scr.escalation_required,
                    "triggered_rules": scr.triggered_rules,
                    "warnings": scr.warnings,
                    "requires_clinician_review": True,
                    "source": "PRELIMINARY_ASR_TRANSCRIPT_UNCONFIRMED",
                }
        res["review_required"] = True
        res["evidence_mutated"] = False
        res["safety_preview"] = safety_preview
        return res

    def synthesize_session_speech(
        self,
        session_id: str,
        session_token: str,
        text: str,
        engine: str | None = None,
        voice_id: str | None = None,
        speed: float = 1.0,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        self.sessions.get_session(session_id, session_token)
        client = self._require_voice_client()
        from backend.app.core.exceptions import SympAkinError
        try:
            return client.synthesize(
                text=text,
                engine=engine,
                voice_id=voice_id,
                speed=speed,
                request_id=request_id,
            )
        except VoiceWorkerUnavailableError as exc:
            http_st = getattr(exc, "http_status", 503)
            err_cd = getattr(exc, "error_code", "VOICE_TTS_ERROR")
            raise SympAkinError(code=err_cd, message=str(exc), http_status=http_st) from exc

    def cancel_session_voice(self, session_id: str, session_token: str, request_id: str | None = None) -> dict[str, Any]:
        self.sessions.get_session(session_id, session_token)
        if self.voice_client is None:
            return {"cancelled_count": 0, "request_id": request_id}
        return self.voice_client.cancel(request_id)
