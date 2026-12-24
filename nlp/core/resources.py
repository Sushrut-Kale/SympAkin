"""Thread-safe Lazy Resource Manager for Cached Offline NLP Terminology Indexes."""

from __future__ import annotations

import threading
from pathlib import Path

from nlp.core.configuration import NLPConfig, load_nlp_config
from nlp.entity_recognition.trie_matcher import LocalTerminologyIndex
from nlp.preprocessing.spelling_corrector import ConservativeMedicalSpellChecker

_LOCK = threading.Lock()
_CACHED_INDEX: dict[str, LocalTerminologyIndex] = {}
_CACHED_SPELLER: dict[str, ConservativeMedicalSpellChecker] = {}


def get_terminology_index(cfg: NLPConfig | None = None, force_rebuild: bool = False) -> LocalTerminologyIndex:
    c = cfg or load_nlp_config()
    key = f"{c.version}:{c.include_research_only_consumer_terms}:{c.max_disease_lexicon_index}:{c.ddxplus_metadata_path}"
    with _LOCK:
        if not force_rebuild and key in _CACHED_INDEX:
            return _CACHED_INDEX[key]
        idx = LocalTerminologyIndex.build_from_v4a_parquet(c)
        _CACHED_INDEX[key] = idx
        return idx


def get_spell_checker(cfg: NLPConfig | None = None, idx: LocalTerminologyIndex | None = None) -> ConservativeMedicalSpellChecker:
    c = cfg or load_nlp_config()
    t_idx = idx or get_terminology_index(c)
    key = f"{c.version}:{len(t_idx.matcher_unrestricted.single_vocab)}"
    with _LOCK:
        if key in _CACHED_SPELLER:
            return _CACHED_SPELLER[key]
        sp = ConservativeMedicalSpellChecker(
            vocabulary=t_idx.matcher_unrestricted.single_vocab,
            min_word_len=c.spelling_min_word_len,
            score_threshold=c.spelling_score_threshold,
            ambiguity_margin=c.spelling_ambiguity_margin,
            protected_medications=t_idx.known_medications,
        )
        _CACHED_SPELLER[key] = sp
        return sp


def clear_resource_caches() -> None:
    with _LOCK:
        _CACHED_INDEX.clear()
        _CACHED_SPELLER.clear()
