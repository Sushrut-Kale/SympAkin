"""Hybrid Medical NER Combining V4.0-B Deterministic Spans & V4.0-C BiomedBERT (Section 10)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from nlp.core.configuration import NLPConfig
from nlp.entity_recognition.ner_engine import LABEL_PRIORITY, RawEntitySpan, recognize_entities
from nlp.entity_recognition.trie_matcher import NOISE_BLOCKLIST, STOPWORDS, LocalTerminologyIndex
from nlp.preprocessing.normalizer import NormalizedText
from nlp.preprocessing.spelling_corrector import ConservativeMedicalSpellChecker, SpellingCandidate


@dataclass
class HybridEntitySpan:
    orig_start: int
    orig_end: int
    norm_start: int
    norm_end: int
    orig_text: str
    norm_text: str
    entity_type: str
    detection_method: str  # rule_trie | rule_pattern | fuzzy_spelling_recovery | transformer_biomedbert | hybrid_agreed
    model_version: str
    source_provenance: str
    entity_detection_confidence: float
    entity_type_confidence: float
    rule_span: RawEntitySpan | None = None
    alternative_types: list[str] = field(default_factory=list)
    spelling_fix: SpellingCandidate | None = None


def _is_valid_transformer_span(text: str, conf: float, min_conf: float) -> bool:
    t = text.strip().lower()
    if not t or conf < min_conf:
        return False
    # Reject bare punctuation / single-character WordPiece noise while preserving all biomedical tokens
    if len(t) == 1 and t not in ("m", "f"):
        return False
    if not re.search(r"[a-z0-9]", t):
        return False
    if re.fullmatch(r"[\W_]+", t):
        return False
    return True


def _map_orig_to_norm_bounds(norm: NormalizedText, os_pos: int, oe_pos: int) -> tuple[int, int]:
    """Approximate normalized bounds when span originated directly on original text."""
    frag = norm.original_text[os_pos:oe_pos].strip().lower()
    if frag:
        idx = norm.normalized_text.lower().find(frag)
        if idx != -1:
            return idx, idx + len(frag)
    return min(os_pos, len(norm.normalized_text)), min(oe_pos, len(norm.normalized_text))


def run_hybrid_ner(
    norm: NormalizedText,
    index: LocalTerminologyIndex,
    spell_checker: ConservativeMedicalSpellChecker,
    cfg: NLPConfig,
    transformer_entities: list[dict[str, Any]] | None = None,
    transformer_model_id: str = "NONE",
    transformer_min_conf: float = 0.45,
) -> tuple[list[HybridEntitySpan], list[SpellingCandidate]]:
    """Reconcile BiomedBERT NER & deterministic rules via conflict-aware arbitration (no SYMPTOM regression)."""
    rule_spans, spell_fixes = recognize_entities(norm, index, spell_checker, cfg)

    # Unrestricted or fallback mode: preserve deterministic V4.0-B spans directly
    if transformer_entities is None:
        return [
            HybridEntitySpan(
                orig_start=sp.orig_start,
                orig_end=sp.orig_end,
                norm_start=sp.norm_start,
                norm_end=sp.norm_end,
                orig_text=sp.orig_text,
                norm_text=sp.norm_text,
                entity_type=sp.entity_type,
                detection_method=(
                    "rule_pattern"
                    if sp.extraction_method.startswith("pattern_")
                    else ("fuzzy_spelling_recovery" if sp.extraction_method == "fuzzy_spelling_recovery" else "rule_trie")
                ),
                model_version="v4_0_b_rules",
                source_provenance=sp.candidates[0].source_dataset if sp.candidates else "curated_rule",
                entity_detection_confidence=round(float(sp.heuristic_score), 4),
                entity_type_confidence=round(float(sp.heuristic_score), 4),
                rule_span=sp,
                spelling_fix=sp.spelling_fix,
            )
            for sp in rule_spans
        ], spell_fixes

    # Conflict-aware / transformer-first hybrid arbitration (V4.0-E-R P1 fix)
    hybrid_list: list[HybridEntitySpan] = []
    curated_high_prec_sources = {"ddxplus_curated_alias", "curated_core", "pattern_allergy", "pattern_risk", "pattern_measurement"}
    is_short_patient_utterance = len(norm.original_text) <= 220

    # 1. Start with all valid BiomedBERT spans without dropping or truncating them on partial overlaps
    for te in transformer_entities:
        t_start = int(te["start"])
        t_end = int(te["end"])
        t_lbl = str(te["label"])
        t_conf = float(te.get("confidence", 0.0))
        t_txt = norm.original_text[t_start:t_end] if 0 <= t_start < t_end <= len(norm.original_text) else str(te.get("text", ""))
        if not _is_valid_transformer_span(t_txt, t_conf, transformer_min_conf):
            continue
        ns, ne = _map_orig_to_norm_bounds(norm, t_start, t_end)
        hybrid_list.append(
            HybridEntitySpan(
                orig_start=t_start,
                orig_end=t_end,
                norm_start=ns,
                norm_end=ne,
                orig_text=t_txt,
                norm_text=t_txt.strip().lower(),
                entity_type=t_lbl,
                detection_method="transformer_biomedbert",
                model_version=transformer_model_id,
                source_provenance="biomedbert_ner_v4_0_c",
                entity_detection_confidence=round(t_conf, 4),
                entity_type_confidence=round(t_conf, 4),
            )
        )

    # 2. Arbitrate deterministic rule spans cleanly without biomedical SYMPTOM F1 clobbering
    for sp in rule_spans:
        is_pattern = sp.extraction_method.startswith("pattern_")
        src = sp.candidates[0].source_dataset.lower() if sp.candidates else ""
        is_curated_patient_rule = (
            is_pattern
            or sp.extraction_method == "fuzzy_spelling_recovery"
            or sp.entity_type in ("ALLERGY", "RISK_FACTOR", "CLINICAL_MEASUREMENT")
            or src in curated_high_prec_sources
        )
        method = "rule_pattern" if is_pattern else ("fuzzy_spelling_recovery" if sp.extraction_method == "fuzzy_spelling_recovery" else "rule_trie")
        prov = sp.candidates[0].source_dataset if sp.candidates else "curated_rule"

        exact_hits = [h for h in hybrid_list if abs(h.orig_start - sp.orig_start) <= 1 and abs(h.orig_end - sp.orig_end) <= 1]
        if exact_hits:
            for h in exact_hits:
                h.detection_method = "hybrid_agreed"
                h.model_version = f"v4_0_b_rules+{transformer_model_id}"
                h.entity_detection_confidence = round(max(h.entity_detection_confidence, float(sp.heuristic_score)), 4)
                if h.rule_span is None:
                    h.rule_span = sp
                if h.spelling_fix is None:
                    h.spelling_fix = sp.spelling_fix
                # Snap off-by-1 whitespace-clipped boundaries on short patient utterances to clean rule token bounds
                if is_short_patient_utterance and (is_curated_patient_rule or h.orig_text != h.orig_text.strip()):
                    h.orig_start, h.orig_end, h.orig_text = sp.orig_start, sp.orig_end, sp.orig_text
                    h.norm_start, h.norm_end, h.norm_text = sp.norm_start, sp.norm_end, sp.norm_text
                    h.source_provenance = prov
                if sp.entity_type != h.entity_type and sp.entity_type not in h.alternative_types:
                    # Only promote explicit ALLERGY / RISK_FACTOR rule patterns that BiomedBERT wasn't trained on
                    if is_pattern and sp.entity_type in ("ALLERGY", "RISK_FACTOR"):
                        h.alternative_types.append(h.entity_type)
                        h.entity_type = sp.entity_type
                    else:
                        h.alternative_types.append(sp.entity_type)
            continue

        partial_hits = [h for h in hybrid_list if max(h.orig_start, sp.orig_start) < min(h.orig_end, sp.orig_end)]
        if partial_hits:
            # On short patient utterances, allow exact multi-word curated symptom phrase (e.g., "chest pain")
            # to supersede a strict anatomical sub-span (e.g., "chest") cleanly.
            strict_anatomical_subspans = (
                is_short_patient_utterance
                and is_curated_patient_rule
                and sp.entity_type == "SYMPTOM"
                and all(
                    h.entity_type == "ANATOMY" and h.orig_start >= sp.orig_start and h.orig_end <= sp.orig_end and (h.orig_end - h.orig_start) < (sp.orig_end - sp.orig_start)
                    for h in partial_hits
                )
            )
            if strict_anatomical_subspans:
                alt_types = sorted({h.entity_type for h in partial_hits if h.entity_type != sp.entity_type})
                for h in partial_hits:
                    hybrid_list.remove(h)
                hybrid_list.append(
                    HybridEntitySpan(
                        orig_start=sp.orig_start,
                        orig_end=sp.orig_end,
                        norm_start=sp.norm_start,
                        norm_end=sp.norm_end,
                        orig_text=sp.orig_text,
                        norm_text=sp.norm_text,
                        entity_type=sp.entity_type,
                        detection_method="hybrid_agreed",
                        model_version=f"v4_0_b_rules+{transformer_model_id}",
                        source_provenance=prov,
                        entity_detection_confidence=round(float(sp.heuristic_score), 4),
                        entity_type_confidence=round(float(sp.heuristic_score), 4),
                        rule_span=sp,
                        alternative_types=alt_types,
                        spelling_fix=sp.spelling_fix,
                    )
                )
            continue

        # Non-overlapping rule additions: pattern rules globally; curated patient phrases/spelling recovery on short inputs
        if is_pattern or (is_short_patient_utterance and is_curated_patient_rule):
            hybrid_list.append(
                HybridEntitySpan(
                    orig_start=sp.orig_start,
                    orig_end=sp.orig_end,
                    norm_start=sp.norm_start,
                    norm_end=sp.norm_end,
                    orig_text=sp.orig_text,
                    norm_text=sp.norm_text,
                    entity_type=sp.entity_type,
                    detection_method=method,
                    model_version="v4_0_b_rules",
                    source_provenance=prov,
                    entity_detection_confidence=round(float(sp.heuristic_score), 4),
                    entity_type_confidence=round(float(sp.heuristic_score), 4),
                    rule_span=sp,
                    spelling_fix=sp.spelling_fix,
                )
            )

    hybrid_list.sort(key=lambda x: (x.orig_start, -(x.orig_end - x.orig_start), -LABEL_PRIORITY.get(x.entity_type, 0)))
    return hybrid_list, spell_fixes
