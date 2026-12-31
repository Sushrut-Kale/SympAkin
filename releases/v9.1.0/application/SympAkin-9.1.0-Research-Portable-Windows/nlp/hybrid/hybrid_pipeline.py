"""Complete V4.0-D Offline Hybrid Medical NLP Pipeline Orchestrator."""
from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

from nlp.attributes.attribute_extractor import attach_clinical_attributes
from nlp.core.configuration import NLPConfig, load_nlp_config
from nlp.core.exceptions import TerminologyIndexUnavailableError
from nlp.core.resources import get_spell_checker, get_terminology_index
from nlp.core.schemas import ClarificationRequest, ExtractedObservation
from nlp.hybrid.candidate_ranker import RankedConceptResult, rank_candidates
from nlp.hybrid.context_clarification_router import (
    ClarificationLoopGuard,
    SeparateConfidences,
    parse_hybrid_answer,
    resolve_hybrid_context,
    route_observation_decision,
)
from nlp.hybrid.hybrid_ner import HybridEntitySpan, run_hybrid_ner
from nlp.hybrid.license_policy import RuntimeProfilePolicy, get_runtime_policy
from nlp.hybrid.multichannel_retriever import MultiChannelConceptRetriever
from nlp.integration.evidence_mapper import CANONICAL_TO_DDXPLUS, SURFACE_TO_DDXPLUS, map_observation_to_backend
from nlp.integration.evidence_validator import validate_for_inference
from nlp.preprocessing.cleaning_and_privacy import detect_language
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.safety.language_safety_bridge import MedicalLanguageSafetyBridge
from nlp.worker.worker_client import LocalNLPWorkerClient, WorkerUnavailableError

ROOT = Path("S:/SympAkin")


class HybridMedicalNLPPipeline:
    """Offline, thread-safe, license-enforcing Hybrid NLP Engine (Rules + V4.0-C Transformers)."""

    def __init__(
        self,
        config: NLPConfig | None = None,
        license_profile: str = "research_only",
        worker_client: LocalNLPWorkerClient | None = None,
        in_process_engine: Any | None = None,
        allow_fallback_to_rules: bool = True,
    ) -> None:
        self.config = config or load_nlp_config()
        self.policy: RuntimeProfilePolicy = get_runtime_policy(license_profile)
        self.worker_client = worker_client
        self.in_process_engine = in_process_engine
        self.allow_fallback_to_rules = allow_fallback_to_rules
        self._lock = threading.RLock()
        self.loop_guard = ClarificationLoopGuard(max_clarifications_per_turn=3)

        try:
            self.lex_index = get_terminology_index(self.config)
            self.spell_checker = get_spell_checker(self.config, self.lex_index)
        except Exception as exc:
            raise TerminologyIndexUnavailableError(f"Terminology load failed: {type(exc).__name__}") from exc

        self.safety_bridge = MedicalLanguageSafetyBridge()

        idx_name = "retrieval_index_research" if self.policy.allow_research_retrieval_index else "retrieval_index_unrestricted"
        idx_dir = ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / idx_name
        self.retriever = MultiChannelConceptRetriever(
            index_dir=idx_dir,
            lex_index=self.lex_index,
            allow_research=self.policy.allow_research_retrieval_index,
            load_dense_vectors=self.policy.allow_semantic_encoder,
        )

    def runtime_status(self) -> dict[str, Any]:
        worker_ok = False
        worker_info: dict[str, Any] = {}
        if self.in_process_engine is not None:
            worker_ok = True
            worker_info = {"mode": "IN_PROCESS_ENGINE", "device": str(self.in_process_engine.device)}
        elif self.worker_client is not None:
            try:
                worker_info = self.worker_client.health()
                worker_ok = worker_info.get("status") == "HYBRID_READY"
            except WorkerUnavailableError as exc:
                worker_info = {"status": "MODEL_UNAVAILABLE", "reason": str(exc)}

        if self.policy.profile_name == "unrestricted":
            state = "HYBRID_READY" if worker_ok else "RULE_ONLY_READY"
        else:
            state = "HYBRID_READY" if worker_ok else ("DEGRADED" if self.allow_fallback_to_rules else "MODEL_UNAVAILABLE")

        return {
            "runtime_state": state,
            "license_profile": self.policy.profile_name,
            "neural_backend_available": worker_ok,
            "worker_details": worker_info,
            "retrieval_index_entries": len(self.retriever.concepts),
            "dense_channel_active": bool(self.retriever.vectors is not None and worker_ok and self.policy.allow_semantic_encoder),
        }

    def _run_neural_ner(self, text: str) -> tuple[list[dict[str, Any]] | None, str, bool]:
        if not self.policy.allow_biomedbert_ner:
            return None, "DISABLED_BY_LICENSE_POLICY", False
        try:
            if self.in_process_engine is not None:
                return self.in_process_engine.extract_entities(text), self.in_process_engine.ner_manifest["model_id"], False
            if self.worker_client is not None:
                return self.worker_client.extract_ner(text), "sympakin_ner_biomedbert_gold_plus_weak_s42", False
        except (WorkerUnavailableError, Exception):
            return None, "FALLBACK_UNAVAILABLE", True
        return None, "NO_NEURAL_WORKER", False

    def _run_neural_encode(self, texts: list[str]) -> tuple[np.ndarray | None, bool]:
        if not texts or not self.policy.allow_semantic_encoder or self.retriever.vectors is None:
            return None, False
        try:
            if self.in_process_engine is not None:
                return self.in_process_engine.sem_encoder.encode(texts, batch_size=32), False
            if self.worker_client is not None:
                return self.worker_client.encode_texts(texts), False
        except (WorkerUnavailableError, Exception):
            return None, True
        return None, False

    def _run_neural_assertions(self, items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]] | None, bool]:
        if not items or not self.policy.allow_assertion_transformer:
            return None, False
        try:
            if self.in_process_engine is not None:
                return [self.in_process_engine.classify_assertion(it["text"], it["start"], it["end"]) for it in items], False
            if self.worker_client is not None:
                return self.worker_client.classify_assertions(items), False
        except (WorkerUnavailableError, Exception):
            return None, True
        return None, False

    def _run_neural_answer(self, dq: str, pr: str) -> tuple[dict[str, Any] | None, bool]:
        if not self.policy.allow_dialogue_transformer:
            return None, False
        try:
            if self.in_process_engine is not None:
                return self.in_process_engine.classify_dialogue_answer(dq, pr), False
            if self.worker_client is not None:
                return self.worker_client.classify_answer(dq, pr), False
        except (WorkerUnavailableError, Exception):
            return None, True
        return None, False

    def analyze(
        self,
        text: str,
        active_question: dict[str, Any] | None = None,
        asked_clarifications: set[str] | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        warnings: list[str] = []
        degraded_flags: list[str] = []

        if not text or not isinstance(text, str) or not text.strip():
            return {
                "pipeline_version": "4.0.0-d",
                "runtime_state": "FAILED",
                "warnings": ["EMPTY_INPUT"],
                "extracted_entities": [],
                "accepted_evidence": [],
                "clarification_requests": [],
                "unsupported_concepts": [],
                "safety_screen": self.safety_bridge.evaluate("", [], []),
                "processing_latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        norm = normalize_clinical_input(text, max_chars=self.config.max_input_chars)
        lang = detect_language(norm.normalized_text)
        if norm.truncated:
            warnings.append(f"INPUT_TRUNCATED_TO_{self.config.max_input_chars}_CHARS")
        if lang not in ("en", "unknown"):
            warnings.append(f"UNSUPPORTED_LANGUAGE_OR_MIXED:{lang}")

        # 1. Early Safety Signal Inspection (raw user text never waits for linking!)
        early_safety = self.safety_bridge.evaluate(norm.original_text, [], [])

        # 2. Hybrid NER (Deterministic Rules + BiomedBERT under research_only)
        nn_ents, ner_model_id, ner_degraded = self._run_neural_ner(norm.original_text)
        if ner_degraded:
            degraded_flags.append("NER_TRANSFORMER_FALLBACK_TO_RULES")

        hybrid_spans, spell_fixes = run_hybrid_ner(
            norm,
            self.lex_index,
            self.spell_checker,
            self.config,
            transformer_entities=nn_ents,
            transformer_model_id=ner_model_id,
        )

        # 3. Batched Dense Query Encoding (1 call for all extracted spans!)
        span_queries = [sp.norm_text for sp in hybrid_spans]
        q_vecs, sem_degraded = self._run_neural_encode(span_queries)
        if sem_degraded:
            degraded_flags.append("SEMANTIC_ENCODER_FALLBACK_TO_LEXICAL")

        # 4. Shadow Assertion Batch (1 call for all spans!)
        ass_items = [{"text": norm.normalized_text, "start": sp.norm_start, "end": sp.norm_end} for sp in hybrid_spans]
        nn_ass_list, ctx_degraded = self._run_neural_assertions(ass_items)
        if ctx_degraded:
            degraded_flags.append("CONTEXT_TRANSFORMER_FALLBACK_TO_RULES")

        # 5. Candidate Retrieval, Hybrid Ranking, Context, Attributes & Backend Evidence Mapping
        observations: list[ExtractedObservation] = []
        clarifications: list[ClarificationRequest] = []
        explainability_trace: list[dict[str, Any]] = []
        routing_summary: list[dict[str, Any]] = []

        for sf in spell_fixes:
            if sf.is_ambiguous:
                clarifications.append(
                    ClarificationRequest(
                        clarification_id=f"clar_spell_{sf.original_token}",
                        trigger_text=sf.original_token,
                        reason="AMBIGUOUS_SPELLING_CORRECTION",
                        prompt=f"Did you mean {' or '.join(sf.competing_candidates)} instead of '{sf.original_token}'?",
                        options=[{"label": w} for w in sf.competing_candidates],
                    )
                )

        # Standalone ambiguous single terms check when NER leaves uncovered ambiguous tokens ("pain", "pressure", "ms")
        if not hybrid_spans:
            import re
            nt_low = norm.normalized_text.lower()
            for amb_t, amb_prompt in [
                ("pain", "Where are you experiencing pain, and what does it feel like?"),
                ("pressure", "Could you clarify what you mean by pressure (e.g., chest pressure, sinus pressure, blood pressure)?"),
                ("ms", "Could you clarify what 'ms' refers to in your description?"),
            ]:
                if re.search(rf"\b{amb_t}\b", nt_low):
                    clarifications.append(
                        ClarificationRequest(
                            clarification_id=f"clar_amb_{amb_t}",
                            trigger_text=amb_t,
                            reason=f"AMBIGUOUS_TERM_{amb_t.upper()}",
                            prompt=amb_prompt,
                            options=[],
                        )
                    )

        for idx, sp in enumerate(hybrid_spans):
            qv = q_vecs[idx] if (q_vecs is not None and idx < len(q_vecs)) else None
            cands = self.retriever.retrieve_candidates(
                sp.norm_text,
                query_vec=qv,
                expected_entity_type=sp.entity_type,
                budget=25,
            )
            ranked: RankedConceptResult = rank_candidates(
                sp.norm_text,
                cands,
                expected_entity_type=sp.entity_type,
                has_dense=(qv is not None),
            )

            shadow_ass = nn_ass_list[idx] if (nn_ass_list and idx < len(nn_ass_list)) else None
            ctx_res = resolve_hybrid_context(norm.normalized_text, sp.norm_start, sp.norm_end, sp.norm_text, shadow_assertion=shadow_ass)

            top_c = ranked.top_candidate
            can_id = top_c["concept_id"] if top_c else (sp.rule_span.candidates[0].canonical_id if (sp.rule_span and sp.rule_span.candidates) else None)
            can_nm = top_c["canonical_name"] if top_c else (sp.rule_span.candidates[0].preferred_term if (sp.rule_span and sp.rule_span.candidates) else sp.norm_text)
            lic_tier = top_c["license_tier"] if top_c else "unrestricted"

            clar_needed = ranked.clarification_needed or ctx_res["context_disagreement"]
            clar_reason = ranked.clarification_reason or ("CONTEXT_ASSERTION_DISAGREEMENT" if ctx_res["context_disagreement"] else None)

            obs = ExtractedObservation(
                entity_type=sp.entity_type,
                original_text=sp.orig_text,
                normalized_text=sp.norm_text,
                start=sp.orig_start,
                end=sp.orig_end,
                canonical_id=can_id,
                canonical_name=can_nm,
                assertion=ctx_res["assertion"],
                temporality=ctx_res["temporality"],
                experiencer=ctx_res["experiencer"],
                attributes={},
                extraction_method=sp.detection_method,
                heuristic_confidence=round(min(sp.entity_detection_confidence, ranked.ranking_confidence if top_c else 0.70), 4),
                score_type="HYBRID_SEPARATE_CONFIDENCES_NOT_PROBABILITY",
                clarification_required=clar_needed,
                ambiguity_reason=clar_reason,
                license_tier=lic_tier,
                source_dataset=sp.source_provenance,
                context_cues={"rule_cues": ctx_res.get("cues", []), "disagreement": ctx_res["disagreement_detail"]},
            )
            obs = map_observation_to_backend(obs, self.lex_index)

            if clar_needed:
                prompt = ranked.clarification_prompt or f"Could you confirm whether '{sp.orig_text}' is currently present or absent?"
                clarifications.append(
                    ClarificationRequest(
                        clarification_id=f"clar_{idx}_{sp.orig_start}",
                        trigger_text=sp.orig_text,
                        reason=clar_reason or "CLARIFICATION_REQUIRED",
                        prompt=prompt,
                        options=[{"label": c["canonical_name"], "concept_id": c["concept_id"]} for c in ranked.candidates[:3]],
                    )
                )

            evidence_supported = bool(obs.backend_evidence_id is not None)
            map_conf = 0.95 if evidence_supported else 0.0
            confs = SeparateConfidences(
                entity_detection=sp.entity_detection_confidence,
                entity_type=sp.entity_type_confidence,
                canonical_linking=ranked.ranking_confidence,
                assertion=float(ctx_res["assertion_confidence"]),
                attribute=0.90,
                dialogue=1.0,
                evidence_mapping=map_conf,
            )
            route_state = route_observation_decision(
                entity_detection_conf=confs.entity_detection,
                linking_conf=confs.canonical_linking,
                mapping_status=obs.mapping_status,
                context_res=ctx_res,
                clarification_needed=clar_needed,
                evidence_supported=evidence_supported,
            )

            observations.append(obs)
            routing_summary.append({
                "mention_text": sp.orig_text,
                "decision_state": route_state,
                "confidences": confs.to_dict(),
                "backend_evidence_id": obs.backend_evidence_id,
                "mapped_value_code": obs.mapped_value_code,
                "mapping_status": obs.mapping_status,
            })
            explainability_trace.append({
                "original_phrase": sp.orig_text,
                "normalized_entity": sp.norm_text,
                "recognition_method": sp.detection_method,
                "entity_type": sp.entity_type,
                "selected_canonical_concept": {"concept_id": can_id, "name": can_nm} if can_id else None,
                "linking_channels": top_c["channels"] if top_c else [],
                "alternative_concepts": [{"concept_id": c["concept_id"], "name": c["canonical_name"], "score": c["hybrid_score"]} for c in ranked.candidates[1:4]],
                "context_interpretation": {"assertion": ctx_res["assertion"], "temporality": ctx_res["temporality"], "experiencer": ctx_res["experiencer"], "policy": ctx_res["decision_policy"]},
                "extracted_attributes": obs.attributes,
                "backend_evidence_id": obs.backend_evidence_id,
                "decision_state": route_state,
            })

        # Clause-scoped deterministic attribute attachment using normalized bounds
        norm_shadow = []
        for obs, sp in zip(observations, hybrid_spans):
            os_, oe_ = obs.start, obs.end
            obs.start, obs.end = sp.norm_start, sp.norm_end
            norm_shadow.append((obs, os_, oe_))
        attach_clinical_attributes(norm.normalized_text, [x[0] for x in norm_shadow])
        for i, (obs, os_, oe_) in enumerate(norm_shadow):
            obs.start, obs.end = os_, oe_
            explainability_trace[i]["extracted_attributes"] = obs.attributes

        # 6. Pre-inference Validation & Accepted/Blocked/Unsupported Partitioning
        val_rep = validate_for_inference(
            observations,
            self.lex_index,
            confidence_threshold=0.38 if self.policy.allow_biomedbert_ner else self.config.clarification_confidence_threshold,
        )

        # 7. Hybrid Answer Parsing (if active_question provided)
        answer_info = None
        if active_question is not None or any(observations) or len(text.split()) <= 8:
            dq_txt = active_question.get("question_text", "") if active_question else ""
            nn_ans, ans_degraded = self._run_neural_answer(dq_txt, norm.normalized_text) if dq_txt else (None, False)
            if ans_degraded:
                degraded_flags.append("DIALOGUE_TRANSFORMER_FALLBACK_TO_RULES")
            parsed_h = parse_hybrid_answer(
                norm.normalized_text,
                active_question=active_question,
                additional_symptom_count=len(val_rep.committable_updates),
                nn_answer_pred=nn_ans,
            )
            rule_p = parsed_h["rule_parse"]
            answer_info = {
                "parsed_type": rule_p.parsed_type,
                "presence_status": rule_p.presence_status,
                "value": rule_p.value,
                "is_correction": rule_p.is_correction,
                "is_ambiguous": rule_p.is_ambiguous or parsed_h["contradiction_detected"],
                "dialogue_confidence": parsed_h["dialogue_confidence"],
                "contradiction_detected": parsed_h["contradiction_detected"],
                "notes": rule_p.notes,
            }
            if parsed_h["clarification_needed"] and parsed_h["clarification_prompt"]:
                clarifications.append(
                    ClarificationRequest(
                        clarification_id="clar_answer_turn",
                        trigger_text=norm.original_text[:60],
                        reason="AMBIGUOUS_OR_CONTRADICTORY_ANSWER",
                        prompt=parsed_h["clarification_prompt"],
                        options=[],
                    )
                )

        # 8. Filter clarification loops & run Final Safety Screening
        filtered_clars = self.loop_guard.filter_new_clarifications(clarifications, asked_clarifications or set())
        final_safety = self.safety_bridge.evaluate(norm.original_text, observations, filtered_clars)
        # Ensure early safety escalation cannot be suppressed
        if early_safety.get("escalation_required") and not final_safety.get("escalation_required"):
            final_safety["escalation_required"] = True
            final_safety["status"] = early_safety.get("status", "ESCALATION_REQUIRED")
            final_safety["triggered_rules"] = early_safety.get("triggered_rules", [])

        any_degraded = bool(degraded_flags)
        runtime_state = "DEGRADED" if any_degraded else ("HYBRID_READY" if (self.worker_client or self.in_process_engine) else "RULE_ONLY_READY")

        return {
            "pipeline_version": "4.0.0-d",
            "runtime_state": runtime_state,
            "license_profile": self.policy.profile_name,
            "language": lang,
            "input_sha256": hashlib.sha256(norm.original_text.encode("utf-8")).hexdigest()[:16],
            "normalized_text": norm.normalized_text,
            "extracted_entities": [obs.to_v31_contract_observation() for obs in observations],
            "decision_routing": routing_summary,
            "accepted_evidence": val_rep.committable_updates,
            "rejected_evidence": val_rep.rejected_invalid,
            "unsupported_concepts": [u.to_v31_contract_observation() for u in val_rep.skipped_unsupported],
            "clarification_requests": [asdict(c) for c in filtered_clars],
            "answer_parse": answer_info,
            "safety_screen": final_safety,
            "explainability_trace": explainability_trace,
            "degraded_reasons": degraded_flags,
            "warnings": warnings,
            "model_versions": {
                "ner_model": ner_model_id,
                "semantic_encoder": "sympakin_semantic_bge_small_en_v1_5_ft" if self.policy.allow_semantic_encoder else "DISABLED_BY_LICENSE_POLICY",
                "context_policy": "v4_0_b_rules_primary+distilbert_shadow",
                "dialogue_model": "sympakin_dialogue_answer_distilbert" if self.policy.allow_dialogue_transformer else "v4_0_b_rules",
            },
            "processing_latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
