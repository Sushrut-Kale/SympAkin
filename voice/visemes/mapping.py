"""Authoritative IPA / eSpeak-NG phoneme-to-viseme registry (15 distinct English visemes)."""
from __future__ import annotations

from dataclasses import dataclass

# 15 strictly distinct Oculus/Microsoft-aligned English speech viseme targets
ENGLISH_VISEMES: tuple[str, ...] = (
    "viseme_sil",
    "viseme_PP",
    "viseme_FF",
    "viseme_TH",
    "viseme_DD",
    "viseme_kk",
    "viseme_CH",
    "viseme_SS",
    "viseme_nn",
    "viseme_RR",
    "viseme_aa",
    "viseme_E",
    "viseme_I",
    "viseme_O",
    "viseme_U",
)

ENGLISH_VISEME_SET: frozenset[str] = frozenset(ENGLISH_VISEMES)


@dataclass(frozen=True)
class VisemeSpec:
    viseme_id: str
    acoustic_class: str
    rel_duration: float
    jaw_hint: float
    energy_expectation: float  # 0.0 (silence) .. 1.0 (open vowel peak)
    is_bilabial: bool = False


VISEME_SPECS: dict[str, VisemeSpec] = {
    "viseme_sil": VisemeSpec("viseme_sil", "SILENCE", 1.15, 0.00, 0.02),
    "viseme_PP": VisemeSpec("viseme_PP", "STOP_BILABIAL", 0.72, 0.00, 0.14, is_bilabial=True),
    "viseme_FF": VisemeSpec("viseme_FF", "FRICATIVE_LABIODENTAL", 0.85, 0.10, 0.25),
    "viseme_TH": VisemeSpec("viseme_TH", "FRICATIVE_DENTAL", 0.82, 0.18, 0.26),
    "viseme_DD": VisemeSpec("viseme_DD", "STOP_ALVEOLAR", 0.68, 0.22, 0.28),
    "viseme_kk": VisemeSpec("viseme_kk", "STOP_VELAR", 0.74, 0.34, 0.30),
    "viseme_CH": VisemeSpec("viseme_CH", "AFFRICATE_POSTALVEOLAR", 0.92, 0.26, 0.42),
    "viseme_SS": VisemeSpec("viseme_SS", "SIBILANT_ALVEOLAR", 0.88, 0.12, 0.38),
    "viseme_nn": VisemeSpec("viseme_nn", "NASAL_LIQUID", 0.78, 0.24, 0.56),
    "viseme_RR": VisemeSpec("viseme_RR", "RHOTIC_APPROXIMANT", 0.82, 0.22, 0.62),
    "viseme_aa": VisemeSpec("viseme_aa", "VOWEL_OPEN", 1.32, 0.72, 0.96),
    "viseme_E": VisemeSpec("viseme_E", "VOWEL_MID_FRONT", 1.12, 0.48, 0.85),
    "viseme_I": VisemeSpec("viseme_I", "VOWEL_HIGH_FRONT", 1.08, 0.24, 0.78),
    "viseme_O": VisemeSpec("viseme_O", "VOWEL_ROUND_MID", 1.24, 0.58, 0.90),
    "viseme_U": VisemeSpec("viseme_U", "VOWEL_ROUND_HIGH", 1.10, 0.20, 0.70),
}

# Maps eSpeak-NG / Kokoro Misaki IPA tokens (single & multi-character) to the 15 English visemes
_IPA_TO_VISEME: dict[str, str] = {
    # Silence & pauses
    " ": "viseme_sil",
    ".": "viseme_sil",
    ",": "viseme_sil",
    "?": "viseme_sil",
    "!": "viseme_sil",
    ";": "viseme_sil",
    ":": "viseme_sil",
    "-": "viseme_sil",
    "—": "viseme_sil",
    "…": "viseme_sil",
    # Bilabials (P, B, M)
    "p": "viseme_PP",
    "b": "viseme_PP",
    "m": "viseme_PP",
    "ᵐ": "viseme_PP",
    # Labiodentals (F, V)
    "f": "viseme_FF",
    "v": "viseme_FF",
    # Interdentals (TH)
    "θ": "viseme_TH",
    "ð": "viseme_TH",
    # Alveolar stops / flaps (T, D)
    "t": "viseme_DD",
    "d": "viseme_DD",
    "ɾ": "viseme_DD",
    "ᵻ": "viseme_I",
    "T": "viseme_DD",
    # Velars & glottal (K, G, NG, H)
    "k": "viseme_kk",
    "ɡ": "viseme_kk",
    "g": "viseme_kk",
    "ŋ": "viseme_kk",
    "h": "viseme_kk",
    "ʔ": "viseme_kk",
    # Postalveolar / palatal (CH, J, SH, ZH)
    "ʧ": "viseme_CH",
    "ʤ": "viseme_CH",
    "ʃ": "viseme_CH",
    "ʒ": "viseme_CH",
    "tʃ": "viseme_CH",
    "dʒ": "viseme_CH",
    "j": "viseme_CH",
    "y": "viseme_I",
    # Sibilants (S, Z)
    "s": "viseme_SS",
    "z": "viseme_SS",
    # Nasals & laterals (N, L)
    "n": "viseme_nn",
    "l": "viseme_nn",
    "ɫ": "viseme_nn",
    "ᵊ": "viseme_E",
    # Rhotics (R)
    "r": "viseme_RR",
    "ɹ": "viseme_RR",
    "ɻ": "viseme_RR",
    "ɚ": "viseme_RR",
    "ɝ": "viseme_RR",
    "ɜ": "viseme_E",
    # Open vowels (AA, AE, AH)
    "a": "viseme_aa",
    "ɑ": "viseme_aa",
    "æ": "viseme_aa",
    "ɐ": "viseme_aa",
    "ʌ": "viseme_aa",
    "aɪ": "viseme_aa",
    "aʊ": "viseme_aa",
    "A": "viseme_E",
    "I": "viseme_aa",
    "W": "viseme_aa",
    # Mid front / schwa (EH, EY, schwa)
    "e": "viseme_E",
    "ɛ": "viseme_E",
    "ə": "viseme_E",
    "eɪ": "viseme_E",
    "ɜː": "viseme_E",
    # High front (IY, IH)
    "i": "viseme_I",
    "ɪ": "viseme_I",
    "iː": "viseme_I",
    # Rounded mid (OW, AO, OY)
    "o": "viseme_O",
    "ɔ": "viseme_O",
    "ɒ": "viseme_O",
    "oʊ": "viseme_O",
    "əʊ": "viseme_O",
    "ɔɪ": "viseme_O",
    "O": "viseme_O",
    "Q": "viseme_O",
    "Y": "viseme_O",
    # Rounded high (UW, UH, W)
    "u": "viseme_U",
    "ʊ": "viseme_U",
    "w": "viseme_U",
    "uː": "viseme_U",
    "ʍ": "viseme_U",
}

_SUPRASEGMENTALS: frozenset[str] = frozenset({"ˈ", "ˌ", "ː", "ˑ", "̃", "̩", "̯", "ʰ", "ʲ", "ʷ", "ˤ", '"', "'"})


def is_suprasegmental(token: str) -> bool:
    return not token or all(ch in _SUPRASEGMENTALS for ch in token)


def ipa_to_viseme(token: str) -> str:
    """Map an eSpeak-NG / Kokoro Misaki IPA token deterministically to one of the 15 English visemes."""
    t = (token or "").strip("ˈˌːˑ")
    if not t:
        return "viseme_sil"
    if t in _IPA_TO_VISEME:
        return _IPA_TO_VISEME[t]
    if len(t) >= 2 and t[:2] in _IPA_TO_VISEME:
        return _IPA_TO_VISEME[t[:2]]
    if t[0] in _IPA_TO_VISEME:
        return _IPA_TO_VISEME[t[0]]
    # Fallback for ASCII English letters if G2P falls back cleanly
    low = t[0].lower()
    ascii_map = {
        "p": "viseme_PP", "b": "viseme_PP", "m": "viseme_PP",
        "f": "viseme_FF", "v": "viseme_FF",
        "t": "viseme_DD", "d": "viseme_DD",
        "k": "viseme_kk", "g": "viseme_kk", "h": "viseme_kk", "q": "viseme_kk", "c": "viseme_kk",
        "s": "viseme_SS", "z": "viseme_SS", "x": "viseme_SS",
        "n": "viseme_nn", "l": "viseme_nn",
        "r": "viseme_RR",
        "a": "viseme_aa",
        "e": "viseme_E",
        "i": "viseme_I", "y": "viseme_I",
        "o": "viseme_O",
        "u": "viseme_U", "w": "viseme_U",
        "j": "viseme_CH",
    }
    return ascii_map.get(low, "viseme_E")


def viseme_registry_payload() -> dict[str, object]:
    """Return full serializable mapping registry for documentation & runtime verification."""
    return {
        "registry_version": "1.0.0",
        "visemes": [
            {
                "viseme_id": vid,
                "acoustic_class": VISEME_SPECS[vid].acoustic_class,
                "rel_duration": VISEME_SPECS[vid].rel_duration,
                "jaw_hint": VISEME_SPECS[vid].jaw_hint,
                "energy_expectation": VISEME_SPECS[vid].energy_expectation,
                "is_bilabial": VISEME_SPECS[vid].is_bilabial,
                "mapped_ipa_tokens": sorted(k for k, v in _IPA_TO_VISEME.items() if v == vid),
            }
            for vid in ENGLISH_VISEMES
        ],
    }
