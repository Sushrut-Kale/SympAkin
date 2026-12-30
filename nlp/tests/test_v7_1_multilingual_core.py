"""Unit tests for V7.1 multilingual NLP core (LID, normalization, transliteration, negation, parity, safety)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.context.assertion_and_context import analyze_utterance_clauses
from nlp.multilingual.dialogue.intents import classify_multilingual_intent
from nlp.multilingual.entity_recognition.extractor import detect_multilingual_safety_flags, reconcile_native_and_translated
from nlp.multilingual.integration.pipeline import analyze_multilingual_turn
from nlp.multilingual.language_detection.lid import detect_language
from nlp.multilingual.normalization.normalizer import normalize_text
from nlp.multilingual.transliteration.transliterator import LocalTransliterator


def test_lid_distinguishes_hindi_and_marathi_same_devanagari() -> None:
    hi = detect_language("मुझे बुखार और सिर में दर्द है।")
    mr = detect_language("मला ताप आहे आणि डोकं दुखतंय.")
    en = detect_language("I have a fever and headache since yesterday.")
    hg = detect_language("Mujhe fever nahi hai but headache hai.")
    mg = detect_language("मला cough नाही पण chest मध्ये pain आहे.")
    assert hi.language == "hi" and hi.script == "Deva"
    assert mr.language == "mr" and mr.script == "Deva"
    assert en.language == "en" and en.script == "Latn"
    assert hg.language == "hi-en" and hg.code_switch_detected is True
    assert mg.language == "mr-en" and mg.code_switch_detected is True


def test_normalization_devanagari_digits_fractions_and_missing_unit() -> None:
    n1 = normalize_text("मुझे १०२ डिग्री बुखार ढाई दिन से है।")
    assert "102" in n1.normalized_text
    assert any(x.missing_unit_ambiguous for x in n1.numeric_expressions)
    assert any(x.value == 2.5 and x.unit == "days" for x in n1.numeric_expressions)
    n2 = normalize_text("मला अडीच दिवस ताप आहे आणि साडेतीन तास डोके दुखतंय.")
    assert any(x.value == 2.5 and x.unit == "days" for x in n2.numeric_expressions)
    assert any(x.value == 3.5 and x.unit == "hours" for x in n2.numeric_expressions)
    n3 = normalize_text("तीन से चार दिन")
    assert any(x.range_low == 3.0 and x.range_high == 4.0 for x in n3.numeric_expressions)


def test_transliteration_keeps_embedded_english() -> None:
    xl = LocalTransliterator()
    r = xl.transliterate("mujhe fever nahi hai lekin headache hai", target_lang="hi")
    assert "fever" in r.embedded_english_kept
    assert "headache" in r.embedded_english_kept
    assert "मुझे" in r.transliterated_text
    assert "नहीं" in r.transliterated_text


def test_negation_scope_contrastive_clauses_and_unknown_not_absent() -> None:
    hi = analyze_multilingual_turn("खांसी नहीं है लेकिन सिरदर्द है")
    by_id = {p["canonical_id"]: p["presence_status"] for p in hi["proposals"]}
    assert by_id.get("E_201") == "ABSENT"
    assert by_id.get("E_55") == "PRESENT"

    mr = analyze_multilingual_turn("मला खोकला नाही पण डोकं दुखतंय.")
    by_mr = {p["canonical_id"]: p["presence_status"] for p in mr["proposals"]}
    assert by_mr.get("E_201") == "ABSENT"
    assert by_mr.get("E_55") == "PRESENT"

    unk = analyze_utterance_clauses("पता नहीं")
    assert unk[0].presence_status == "UNKNOWN"
    assert unk[0].negation_triggered is False

    unk_mr = analyze_utterance_clauses("माहीत नाही")
    assert unk_mr[0].presence_status == "UNKNOWN"


def test_temporality_experiencer_and_laterality() -> None:
    fam = analyze_multilingual_turn("मेरे पिताजी को मधुमेह है।")
    assert fam["proposals"][0]["experiencer"] == "FAMILY"
    assert fam["proposals"][0]["eligible_for_active_reasoning"] is False

    hist = analyze_multilingual_turn("मला गेल्या वर्षी ताप आला होता.")
    assert hist["proposals"][0]["temporality"] == "HISTORICAL"
    assert hist["proposals"][0]["eligible_for_active_reasoning"] is False

    hypo = analyze_multilingual_turn("अगर मुझे बुखार हुआ तो?")
    assert hypo["proposals"][0]["temporality"] == "HYPOTHETICAL"
    assert hypo["proposals"][0]["eligible_for_active_reasoning"] is False

    lat = analyze_multilingual_turn("majha ujva haat dukhtoy")
    assert lat["clauses"][0]["laterality"] == "RIGHT"
    assert any(p["anatomy_region_id"] == "hand_right" for p in lat["proposals"])


def test_multilingual_safety_and_intent_isolation() -> None:
    sf_hi = analyze_multilingual_turn("सीने में दर्द है और सांस लेने में तकलीफ है")
    assert any(f["rule_id"] == "RF_ACUTE_CHEST_CARDIORESPIRATORY" for f in sf_hi["safety_flags"])
    sf_mr = analyze_multilingual_turn("मला रक्ताची उलटी झाली")
    assert any(f["rule_id"] == "RF_SEVERE_BLEEDING_SHOCK" for f in sf_mr["safety_flags"])

    # Isolated affirmative must NEVER auto-confirm unrelated evidence
    i_yes = classify_multilingual_intent("हाँ")
    assert i_yes.intent == "YES" and i_yes.requires_bound_proposal is True
    i_ho = classify_multilingual_intent("होय")
    assert i_ho.intent == "YES" and i_ho.requires_bound_proposal is True
    i_unk = classify_multilingual_intent("माहीत नाही")
    assert i_unk.intent == "UNKNOWN"

    # Never auto-commit any extracted proposal
    assert sf_hi["evidence_mutated"] is False
    assert all(p["requires_confirmation"] is True for p in sf_hi["proposals"])


def test_native_and_translation_disagreement_triggers_clarification() -> None:
    n_props = analyze_multilingual_turn("मुझे बुखार नहीं है")["proposals"]
    from nlp.multilingual.entity_recognition.extractor import extract_from_text_lexicon
    np_obj = extract_from_text_lexicon("मुझे बुखार नहीं है", "native_lexicon")
    tp_obj = extract_from_text_lexicon("I have a fever", "translation_bridge")
    merged, disagree = reconcile_native_and_translated(np_obj, tp_obj)
    assert len(disagree) == 1
    assert merged[0].requires_clarification is True
    assert merged[0].presence_status == "ABSENT"  # native preserved, NOT silently flipped!
