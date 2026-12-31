"""Unified offline multilingual NLP turn pipeline (zero external APIs, zero auto-commit)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from nlp.multilingual.context.assertion_and_context import analyze_utterance_clauses
from nlp.multilingual.dialogue.intents import classify_multilingual_intent
from nlp.multilingual.entity_recognition.extractor import (
    MultilingualEntityProposal,
    detect_multilingual_safety_flags,
    extract_from_text_lexicon,
    reconcile_native_and_translated,
)
from nlp.multilingual.language_detection.lid import detect_language
from nlp.multilingual.normalization.normalizer import normalize_text
from nlp.multilingual.transliteration.transliterator import LocalTransliterator

LANGUAGE_MODEL_VERSION = "sympakin_lid_lexicon_v7_1_0"

_DEFAULT_TRANSLITERATOR: LocalTransliterator | None = None


def get_default_transliterator() -> LocalTransliterator:
    global _DEFAULT_TRANSLITERATOR
    if _DEFAULT_TRANSLITERATOR is None:
        _DEFAULT_TRANSLITERATOR = LocalTransliterator()
    return _DEFAULT_TRANSLITERATOR


@dataclass(frozen=True)
class MultilingualTurnResult:
    payload: dict[str, Any]


def analyze_multilingual_turn(
    text: str,
    *,
    input_language: str = "AUTO",
    response_language: str = "en",
    translator: Callable[[str, str, str], str] | None = None,
    translation_model_version: str = "none",
    transliterator: LocalTransliterator | None = None,
) -> dict[str, Any]:
    """Run full offline multilingual analysis preserving original text and separating interpretations."""
    orig = text or ""
    norm = normalize_text(orig)
    lid = detect_language(norm.normalized_text, user_preference=input_language)

    # Transliterate Romanized Hindi/Marathi or mixed Romanized text without overwriting original
    translit_obj = None
    translit_text = norm.normalized_text
    if lid.is_romanized or (lid.code_switch_detected and lid.script == "Latn" and lid.primary_indic):
        xl = transliterator or get_default_transliterator()
        target_ind = lid.primary_indic or ("mr" if input_language.upper() == "MARATHI" else "hi")
        translit_obj = xl.transliterate(norm.normalized_text, target_lang=target_ind)
        translit_text = translit_obj.transliterated_text

    # Analyze clauses on normalized text (and transliterated when Romanized)
    clauses_norm = analyze_utterance_clauses(norm.normalized_text)
    native_props = extract_from_text_lexicon(norm.normalized_text, extraction_source="native_lexicon")

    if translit_obj is not None:
        xl_props = extract_from_text_lexicon(translit_text, extraction_source="transliterated_lexicon")
        seen_cids = {p.canonical_id for p in native_props}
        has_specific_pain = bool(seen_cids & {"E_55", "E_144"})
        for xp in xl_props:
            if xp.canonical_id == "E_53" and has_specific_pain:
                continue
            if xp.canonical_id not in seen_cids:
                native_props.append(xp)
                seen_cids.add(xp.canonical_id)

    # Optional local offline translation bridge (Indic -> English) when non-English content is present
    translated_en: str | None = None
    interp_status = "NATIVE_ONLY"
    disagreements: list[dict[str, Any]] = []
    final_props: list[MultilingualEntityProposal] = native_props

    needs_translation = lid.language in ("hi", "mr", "hi-en", "mr-en", "mixed") or lid.script in ("Deva", "Mixed")
    if needs_translation and translator is not None:
        src_code = "mar_Deva" if (lid.primary_indic == "mr" or input_language.upper() == "MARATHI") else "hin_Deva"
        src_input = translit_text if translit_obj is not None else norm.normalized_text
        try:
            translated_en = translator(src_input, src_code, "eng_Latn")
            if translated_en and translated_en.strip():
                tr_props = extract_from_text_lexicon(translated_en, extraction_source="translation_bridge")
                final_props, disagreements = reconcile_native_and_translated(native_props, tr_props)
                interp_status = "DISAGREEMENT_CLARIFY" if disagreements else "NATIVE_AND_TRANSLATED_AGREE"
        except Exception:
            interp_status = "TRANSLATION_FAILED_NATIVE_FALLBACK"

    # Independent multilingual safety check (run on BOTH original/normalized AND translated text!)
    safety_flags = detect_multilingual_safety_flags(norm.normalized_text, clauses_norm)
    if translit_obj is not None:
        for sf in detect_multilingual_safety_flags(translit_text):
            if all(existing.rule_id != sf.rule_id for existing in safety_flags):
                safety_flags.append(sf)
    if translated_en:
        for sf in detect_multilingual_safety_flags(translated_en):
            if all(existing.rule_id != sf.rule_id for existing in safety_flags):
                safety_flags.append(sf)

    intent = classify_multilingual_intent(norm.normalized_text)

    # Determine canonical doctor response language
    resp_lang = (response_language or "en").lower()
    if resp_lang == "auto":
        resp_lang = lid.primary_indic or ("en" if lid.language == "en" else "en")
    else:
        resp_lang = resp_lang[:2] if resp_lang[:2] in ("en", "hi", "mr") else "en"

    return {
        "input_language": input_language,
        "detected_language": lid.language,
        "primary_indic": lid.primary_indic,
        "response_language": resp_lang,
        "script": lid.script,
        "code_switch_detected": lid.code_switch_detected,
        "is_romanized": lid.is_romanized,
        "lid_confidence": round(lid.confidence, 4),
        "lid_ambiguous": lid.ambiguous,
        "original_text": orig,
        "normalized_text": norm.normalized_text,
        "normalization_warnings": list(norm.warnings),
        "numeric_expressions": norm.to_dict()["numeric_expressions"],
        "transliteration": translit_obj.to_dict() if translit_obj else None,
        "translated_interpretation": translated_en,
        "interpretation_status": interp_status,
        "clauses": [c.to_dict() for c in clauses_norm],
        "dialogue_intent": {
            "intent": intent.intent,
            "confidence": intent.confidence,
            "is_isolated_affirmative": intent.is_isolated_affirmative,
            "requires_bound_proposal": intent.requires_bound_proposal,
        },
        "proposals": [p.to_dict() for p in final_props],
        "disagreements": disagreements,
        "safety_flags": [
            {"rule_id": sf.rule_id, "matched_trigger": sf.matched_trigger, "uncertain_language": sf.uncertain_language}
            for sf in safety_flags
        ],
        "evidence_mutated": False,
        "language_model_version": LANGUAGE_MODEL_VERSION,
        "translation_model_version": translation_model_version if translated_en else "none",
    }
