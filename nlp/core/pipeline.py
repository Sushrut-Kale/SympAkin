"""End-to-End Deterministic Offline Medical NLP Pipeline (V4.0-B)."""

from __future__ import annotations

import time
from typing import Any

from nlp.attributes.attribute_extractor import attach_clinical_attributes
from nlp.context.context_resolver import resolve_entity_context
from nlp.core.configuration import NLPConfig, load_nlp_config
from nlp.core.resources import get_spell_checker, get_terminology_index
from nlp.core.schemas import (
    ClarificationRequest,
    ExtractedObservation,
    NLPPipelineOutput,
)
from nlp.dialogue.answer_parser import parse_structured_answer
from nlp.entity_linking.linker import link_and_check_ambiguity
from nlp.entity_recognition.ner_engine import recognize_entities
from nlp.integration.evidence_mapper import map_observation_to_backend
from nlp.preprocessing.cleaning_and_privacy import detect_language
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.safety.language_safety_bridge import MedicalLanguageSafetyBridge


class MedicalNLPPipeline:
    """Self-contained, stateless, thread-safe deterministic NLP engine."""

    def __init__(self, config: NLPConfig | None = None) -> None:
        self.config = config or load_nlp_config()
        self.index = get_terminology_index(self.config)
        self.spell_checker = get_spell_checker(self.config, self.index)
        self.safety_bridge = MedicalLanguageSafetyBridge()

    def analyze(
        self,
        text: str,
        active_question: dict[str, Any] | None = None,
        recent_symptoms: list[str] | None = None,
    ) -> NLPPipelineOutput:
        t0 = time.perf_counter()
        norm = normalize_clinical_input(text, max_chars=self.config.max_input_chars)
        lang = detect_language(norm.normalized_text)
        warnings: list[str] = []
        if norm.truncated:
            warnings.append(f"INPUT_TRUNCATED_TO_{self.config.max_input_chars}_CHARS")
        if lang not in ("en", "unknown"):
            warnings.append(f"NON_ENGLISH_OR_MIXED_INPUT_DETECTED:{lang}")

        raw_spans, spell_fixes = recognize_entities(norm, self.index, self.spell_checker, self.config)
        observations: list[ExtractedObservation] = []
        clarifications: list[ClarificationRequest] = []
        unsupported: list[ExtractedObservation] = []

        # Catch ambiguous spell checks even if no trie hit was emitted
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

        # Standalone ambiguous single terms like "pressure" when not attached to longer span
        ntxt_low = norm.normalized_text.lower()
        if not raw_spans:
            import re
            for term_amb in ("pressure", "ms"):
                m_a = re.search(rf"\b{term_amb}\b", ntxt_low)
                if m_a:
                    os_a, oe_a = norm.map_span_to_original(m_a.start(), m_a.end())
                    clarifications.append(
                        ClarificationRequest(
                            clarification_id=f"clar_amb_{os_a}",
                            trigger_text=norm.original_text[os_a:oe_a],
                            reason=f"AMBIGUOUS_TERM_{term_amb.upper()}",
                            prompt=f"Could you clarify what you mean by '{norm.original_text[os_a:oe_a]}'?",
                            options=[],
                        )
                    )

        for sp in raw_spans:
            cands, clar, amb_reason = link_and_check_ambiguity(sp, norm.original_text, self.index)
            ctx = resolve_entity_context(norm.normalized_text, sp.norm_start, sp.norm_end, sp.norm_text)

            top_cand = cands[0] if cands else None
            obs = ExtractedObservation(
                entity_type=top_cand.entity_type if top_cand else sp.entity_type,
                original_text=sp.orig_text,
                normalized_text=sp.norm_text,
                start=sp.orig_start,
                end=sp.orig_end,
                canonical_id=top_cand.canonical_id if top_cand else None,
                canonical_name=top_cand.preferred_term if top_cand else None,
                assertion=ctx["assertion"],
                temporality=ctx["temporality"],
                experiencer=ctx["experiencer"],
                extraction_method=sp.extraction_method,
                heuristic_confidence=round(min(sp.heuristic_score, top_cand.lexical_score if top_cand else 0.7), 3),
                candidates=cands,
                clarification_required=clar is not None,
                ambiguity_reason=amb_reason,
                license_tier=top_cand.license_tier if top_cand else "unrestricted",
                source_dataset=top_cand.source if top_cand else "rules",
                context_cues=ctx,
            )
            map_observation_to_backend(obs, self.index)
            if clar is not None:
                clarifications.append(clar)
            observations.append(obs)
            if obs.mapping_status == "UNSUPPORTED":
                unsupported.append(obs)

            # Dual assertion emit when "My father has diabetes, but I do not" or "I cough last week, gone now"
            if ctx.get("self_negated_followup") and obs.experiencer == "FAMILY_MEMBER":
                self_obs = ExtractedObservation(
                    entity_type=obs.entity_type,
                    original_text=obs.original_text,
                    normalized_text=obs.normalized_text,
                    start=obs.start,
                    end=obs.end,
                    canonical_id=obs.canonical_id,
                    canonical_name=obs.canonical_name,
                    assertion="ABSENT",
                    temporality="CURRENT",
                    experiencer="PATIENT",
                    extraction_method=f"{obs.extraction_method}+elided_self_negation",
                    heuristic_confidence=obs.heuristic_confidence,
                    candidates=obs.candidates,
                    license_tier=obs.license_tier,
                    source_dataset=obs.source_dataset,
                    context_cues={"derived_from_self_negated_followup": True},
                )
                map_observation_to_backend(self_obs, self.index)
                observations.append(self_obs)

        # Attach attributes cleanly in normalized coordinate space (then preserve values)
        norm_shadow = []
        for o, sp in zip([x for x in observations if not x.context_cues.get("derived_from_self_negated_followup")], raw_spans):
            # Temporarily attach attributes using norm offsets
            orig_s, orig_e = o.start, o.end
            o.start, o.end = sp.norm_start, sp.norm_end
            norm_shadow.append((o, orig_s, orig_e))
        attach_clinical_attributes(norm.normalized_text, [x[0] for x in norm_shadow])
        for o, orig_s, orig_e in norm_shadow:
            o.start, o.end = orig_s, orig_e

        # Structured answer parsing (run when active_question is supplied OR no entity spans exist / correction/skip cue detected)
        if active_question is not None or not observations:
            ans_parse = parse_structured_answer(
                norm.normalized_text,
                active_question=active_question,
                additional_symptom_count=len(observations),
            )
        else:
            # Still detect explicit answer corrections or compound Yes/No answers alongside observations
            ap_probe = parse_structured_answer(
                norm.normalized_text,
                active_question=None,
                additional_symptom_count=len(observations),
            )
            ans_parse = ap_probe if ap_probe.parsed_type in ("CORRECTION", "SKIPPED", "MULTIPLE", "AMBIGUOUS_BINARY") else None
        # Attach short standalone duration/pronoun follow-up to single active/recent symptom
        if recent_symptoms and not observations and ans_parse is not None and ans_parse.parsed_type == "NUMERICAL":
            if len(recent_symptoms) == 1:
                warnings.append(f"CONTEXT_DURATION_LINKED_TO_RECENT_SYMPTOM:{recent_symptoms[0]}")
            else:
                clarifications.append(
                    ClarificationRequest(
                        clarification_id="clar_antecedent",
                        trigger_text=norm.original_text,
                        reason="AMBIGUOUS_PRONOUN_OR_DURATION_ANTECEDENT",
                        prompt=f"Which symptom does '{norm.original_text}' apply to?",
                        options=[{"label": s} for s in recent_symptoms],
                    )
                )

        if ans_parse is not None and ans_parse.clarification_prompt:
            clarifications.append(
                ClarificationRequest(
                    clarification_id="clar_answer",
                    trigger_text=norm.original_text,
                    reason="AMBIGUOUS_STRUCTURED_ANSWER",
                    prompt=ans_parse.clarification_prompt,
                    options=[{"label": "Yes"}, {"label": "No"}, {"label": "Not sure"}],
                )
            )

        safety_res = self.safety_bridge.evaluate(norm.original_text, observations, clarifications)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return NLPPipelineOutput(
            pipeline_version=self.config.version,
            language=lang,
            normalized_text=norm.normalized_text,
            observations=observations,
            clarifications=clarifications,
            unsupported_observations=unsupported,
            answer_parse=ans_parse,
            safety_bridge=safety_res,
            warnings=warnings,
            latency_ms=elapsed_ms,
        )
