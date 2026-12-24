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
    if not t or len(t) < 3 or conf < min_conf:
        return False
    if t in STOPWORDS or t in NOISE_BLOCKLIST or t.isdigit():
        return False
    # Reject bare punctuation fragments from WordPiece subwords
    if not re.search(r"[a-z]{2,}", t):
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
    """Reconcile deterministic rule spans and BiomedBERT NER predictions with exact-match priority."""
    rule_spans, spell_fixes = recognize_entities(norm, index, spell_checker, cfg)

    hybrid_list: list[HybridEntitySpan] = []
    for sp in rule_spans:
        is_pattern = sp.extraction_method.startswith("pattern_")
        method = "rule_pattern" if is_pattern else ("fuzzy_spelling_recovery" if sp.extraction_method == "fuzzy_spelling_recovery" else "rule_trie")
        prov = sp.candidates[0].source_dataset if sp.candidates else "curated_rule"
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

    # Reconcile transformer predictions (if enabled under permitted profile)
    if transformer_entities:
        for te in transformer_entities:
            t_start = int(te["start"])
            t_end = int(te["end"])
            t_lbl = str(te["label"])
            t_conf = float(te.get("confidence", 0.0))
            t_txt = norm.original_text[t_start:t_end] if 0 <= t_start < t_end <= len(norm.original_text) else str(te.get("text", ""))
            if not _is_valid_transformer_span(t_txt, t_conf, transformer_min_conf):
                continue

            # Check overlap against existing rule spans
            overlapping_idx = [
                i for i, h in enumerate(hybrid_list)
                if max(h.orig_start, t_start) < min(h.orig_end, t_end)
            ]
            if not overlapping_idx:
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
            else:
                # Never overwrite a validated exact match; upgrade exact-boundary match to hybrid_agreed!
                for idx in overlapping_idx:
                    h = hybrid_list[idx]
                    if abs(h.orig_start - t_start) <= 1 and abs(h.orig_end - t_end) <= 1:
                        h.detection_method = "hybrid_agreed"
                        h.model_version = f"v4_0_b_rules+{transformer_model_id}"
                        h.entity_detection_confidence = round(max(h.entity_detection_confidence, t_conf), 4)
                        if t_lbl != h.entity_type and t_lbl not in h.alternative_types:
                            h.alternative_types.append(t_lbl)
                    else:
                        # Record alternative interpretation without clobbering validated rule span
                        if t_lbl != h.entity_type and t_lbl not in h.alternative_types:
                            h.alternative_types.append(t_lbl)

    # Final overlap & sort cleanup preserving longest curated / highest-priority non-overlapping spans
    hybrid_list.sort(key=lambda x: (x.orig_start, -(x.orig_end - x.orig_start), -LABEL_PRIORITY.get(x.entity_type, 0)))
    return hybrid_list, spell_fixes
