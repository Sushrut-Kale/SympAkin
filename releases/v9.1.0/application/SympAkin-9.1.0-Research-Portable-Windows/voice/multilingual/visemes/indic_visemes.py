"""Hindi & Marathi IPA phoneme-to-viseme extension mapping onto the 15 English facial visemes.

Handles:
- Aspirated stops (pʰ, bʰ, tʰ, dʰ, kʰ, gʰ, tʃʰ, dʒʰ)
- Retroflex consonants (ʈ, ɖ, ɳ, ɭ, ʂ, ɽ)
- Dental stops (t̪, d̪)
- Marathi alveolar affricates (ts, dz) and retroflex lateral (ɭ — ळ)
- Nasalized vowels (ã, ĩ, ũ, ẽ, õ, ɑ̃)
- Devanagari long/short vowels (aː, iː, uː, eː, oː, æ, ɔ, ə, ɐ)

Reuses existing visually equivalent facial morphs honestly without inventing redundant morph targets.
"""
from __future__ import annotations

from voice.visemes.mapping import ENGLISH_VISEMES, ipa_to_viseme

INDIC_IPA_TO_VISEME: dict[str, str] = {
    # Aspirated bilabials
    "pʰ": "viseme_PP", "bʰ": "viseme_PP", "bʱ": "viseme_PP", "mʱ": "viseme_PP",
    # Aspirated/dental/retroflex stops & flaps
    "t̪": "viseme_TH", "d̪": "viseme_TH", "t̪ʰ": "viseme_TH", "d̪ʱ": "viseme_TH", "d̪ʰ": "viseme_TH",
    "ʈ": "viseme_DD", "ɖ": "viseme_DD", "ʈʰ": "viseme_DD", "ɖʱ": "viseme_DD", "ɖʰ": "viseme_DD",
    "ɽ": "viseme_RR", "ɽʱ": "viseme_RR", "ɽʰ": "viseme_RR", "ɾ": "viseme_RR", "r": "viseme_RR",
    "tʰ": "viseme_DD", "dʰ": "viseme_DD", "dʱ": "viseme_DD",
    # Velar / uvular / glottal (incl. Hindi nukta q/x/ɣ)
    "kʰ": "viseme_kk", "ɡʱ": "viseme_kk", "gʰ": "viseme_kk", "q": "viseme_kk", "x": "viseme_kk",
    "ɣ": "viseme_kk", "ɦ": "viseme_kk", "h": "viseme_kk", "ŋ": "viseme_kk",
    # Palatal & Marathi alveolar affricates
    "tʃʰ": "viseme_CH", "dʒʱ": "viseme_CH", "dʒʰ": "viseme_CH", "c": "viseme_CH", "ɟ": "viseme_CH",
    "ts": "viseme_SS", "dz": "viseme_SS", "tɕ": "viseme_CH", "dʑ": "viseme_CH",
    # Retroflex & palatal sibilants
    "ʂ": "viseme_CH", "ɕ": "viseme_CH", "ʃ": "viseme_CH", "s": "viseme_SS", "z": "viseme_SS",
    # Nasals & laterals (incl. Marathi ळ retroflex lateral ɭ)
    "ɳ": "viseme_nn", "ɲ": "viseme_nn", "ɭ": "viseme_nn", "l": "viseme_nn", "n": "viseme_nn",
    "n̪": "viseme_nn", "nʱ": "viseme_nn", "lʱ": "viseme_nn",
    # Labiodental / approximant (Hindi/Marathi व -> ʋ)
    "ʋ": "viseme_FF", "v": "viseme_FF", "f": "viseme_FF", "w": "viseme_U",
    "j": "viseme_I",
    # Vowels (short, long, nasalized)
    "aː": "viseme_aa", "ɑː": "viseme_aa", "ã": "viseme_aa", "ɑ̃": "viseme_aa", "ʌ": "viseme_aa", "ɐ": "viseme_aa",
    "ə": "viseme_E", "eː": "viseme_E", "ɛː": "viseme_E", "ẽ": "viseme_E", "æ": "viseme_aa", "ɛ": "viseme_E",
    "iː": "viseme_I", "ĩ": "viseme_I", "ɪ": "viseme_I", "i": "viseme_I",
    "oː": "viseme_O", "õ": "viseme_O", "ɔː": "viseme_O", "ɔ": "viseme_O", "o": "viseme_O",
    "uː": "viseme_U", "ũ": "viseme_U", "ʊ": "viseme_U", "u": "viseme_U",
    # Diphthongs common in Hindi/Marathi
    "əɪ": "viseme_aa", "əʊ": "viseme_O", "aɪ": "viseme_aa", "aʊ": "viseme_O",
}


def indic_ipa_to_viseme(token: str) -> str:
    """Map an Indic or English IPA phoneme deterministically to the 15 English facial visemes."""
    raw = (token or "").strip("ˈˌˑ")
    if not raw:
        return "viseme_sil"
    if raw in INDIC_IPA_TO_VISEME:
        return INDIC_IPA_TO_VISEME[raw]
    # Strip combining nasal/breath diacritics after direct lookup
    base = raw.replace("̃", "").replace("ː", "").replace("ʰ", "").replace("ʱ", "").replace("̪", "").replace("̥", "")
    if base in INDIC_IPA_TO_VISEME:
        return INDIC_IPA_TO_VISEME[base]
    return ipa_to_viseme(base or raw)


def indic_viseme_registry_payload() -> dict[str, object]:
    return {
        "registry_version": "1.0.0-v7.1",
        "shared_facial_morph_inventory": list(ENGLISH_VISEMES),
        "new_morph_targets_authored": 0,
        "rationale": "Visual equivalence mapping suffices for Hindi/Marathi aspirated, dental, retroflex, and nasalized phonemes; facial animation reuses the validated 15 visemes + 45 ARKit controls honestly.",
        "articulation_groups": {
            "aspirated_stops": ["pʰ", "bʰ", "tʰ", "dʰ", "kʰ", "gʰ", "tʃʰ", "dʒʰ"],
            "retroflex_consonants": ["ʈ", "ɖ", "ɳ", "ɭ", "ʂ", "ɽ"],
            "dental_stops": ["t̪", "d̪", "t̪ʰ", "d̪ʱ"],
            "marathi_specific": ["ɭ", "ts", "dz"],
            "nasalized_vowels": ["ã", "ĩ", "ũ", "ẽ", "õ"],
        },
        "mapping": INDIC_IPA_TO_VISEME,
    }
