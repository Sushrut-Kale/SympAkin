"""Local offline phonemization helpers (Piper eSpeak-NG primary + deterministic rule fallback).

License note: bundled eSpeak-NG phonemizer inside piper-tts/phonemizer carries GPL-3.0 terms;
documented explicitly in SPEECH_MODEL_LICENSE_REGISTRY.json and PHONEMIZATION_IMPLEMENTATION_REPORT.md.
"""
from __future__ import annotations

import re
from typing import Any

from voice.tts.pronunciation import normalize_for_speech
from voice.visemes.mapping import is_suprasegmental

# Compact fallback medical & common grapheme-to-phoneme hints used strictly if eSpeak-NG is absent
_DIGRAPHS: tuple[tuple[str, str], ...] = (
    ("th", "θ"),
    ("sh", "ʃ"),
    ("ch", "ʧ"),
    ("ph", "f"),
    ("ng", "ŋ"),
    ("oo", "u"),
    ("ee", "i"),
    ("ea", "i"),
    ("ou", "oʊ"),
    ("ow", "oʊ"),
    ("oi", "ɔɪ"),
    ("oy", "ɔɪ"),
    ("ai", "eɪ"),
    ("ay", "eɪ"),
    ("ck", "k"),
    ("qu", "kw"),
)


def fallback_phonemize(text: str) -> list[str]:
    """Deterministic zero-dependency English G2P fallback (marked as approximate)."""
    norm = normalize_for_speech(text).lower()
    tokens: list[str] = []
    words = re.findall(r"[a-z]+|[.,?!;:]", norm)
    for w_idx, w in enumerate(words):
        if w in ".,?!;:":
            tokens.append(w)
            continue
        if w_idx > 0:
            tokens.append(" ")
        i = 0
        while i < len(w):
            matched = False
            for dg, ipa in _DIGRAPHS:
                if w.startswith(dg, i):
                    tokens.append(ipa)
                    i += len(dg)
                    matched = True
                    break
            if not matched:
                tokens.append(w[i])
                i += 1
    return tokens


def filter_speakable_phonemes(raw_tokens: list[str]) -> list[str]:
    """Strip bare stress/length marks while keeping meaningful phonemes and word/clause pauses."""
    out: list[str] = []
    for tok in raw_tokens:
        if is_suprasegmental(tok):
            continue
        cleaned = tok.strip("ˈˌːˑ")
        if cleaned:
            out.append(cleaned)
    return out


def phonemize_with_piper(piper_voice: Any, text: str) -> tuple[list[str], str]:
    """Extract IPA phoneme sequence from a loaded PiperVoice (local eSpeak-NG), with deterministic fallback."""
    norm = normalize_for_speech(text)
    if piper_voice is not None and hasattr(piper_voice, "phonemize"):
        try:
            nested = piper_voice.phonemize(norm)
            flat: list[str] = []
            for s_idx, sent in enumerate(nested):
                if s_idx > 0:
                    flat.append(".")
                flat.extend(str(tok) for tok in sent)
            cleaned = filter_speakable_phonemes(flat)
            if cleaned:
                return cleaned, "espeak_ng_piper"
        except Exception:
            pass
    return filter_speakable_phonemes(fallback_phonemize(norm)), "rule_fallback"
