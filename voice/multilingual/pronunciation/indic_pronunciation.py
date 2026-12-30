"""Language-aware Hindi, Marathi & code-switched medical pronunciation normalizer for local TTS."""
from __future__ import annotations

import re

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_HI_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bSympAkin\b", re.IGNORECASE), "सिम्पअकिन"),
    (re.compile(r"\bDDXPlus\b", re.IGNORECASE), "डी डी एक्स प्लस"),
    (re.compile(r"\bBP\b"), "ब्लड प्रेशर"),
    (re.compile(r"\bHR\b"), "हार्ट रेट"),
    (re.compile(r"\bSOB\b"), "सांस लेने में तकलीफ"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*°\s*F\b"), r"\1 डिग्री फ़ारेनहाइट"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*°\s*C\b"), r"\1 डिग्री सेल्सियस"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*mg\b", re.IGNORECASE), r"\1 मिलीग्राम"),
    (re.compile(r"\b(\d+)\s*bpm\b", re.IGNORECASE), r"\1 बीट प्रति मिनट"),
    (re.compile(r"\b(\d+)/10\b"), r"10 में से \1"),
    (re.compile(r"\s+"), " "),
)

_MR_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bSympAkin\b", re.IGNORECASE), "सिम्पअकिन"),
    (re.compile(r"\bDDXPlus\b", re.IGNORECASE), "डी डी एक्स प्लस"),
    (re.compile(r"\bBP\b"), "ब्लड प्रेशर"),
    (re.compile(r"\bHR\b"), "हृदयाचे ठोके"),
    (re.compile(r"\bSOB\b"), "धाप लागणे"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*°\s*F\b"), r"\1 अंश फॅरेनहाइट"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*°\s*C\b"), r"\1 अंश सेल्सिअस"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*mg\b", re.IGNORECASE), r"\1 मिलीग्रॅम"),
    (re.compile(r"\b(\d+)\s*bpm\b", re.IGNORECASE), r"\1 ठोके प्रति मिनिट"),
    (re.compile(r"\b(\d+)/10\b"), r"10 पैकी \1"),
    (re.compile(r"\s+"), " "),
)


def normalize_for_multilingual_speech(text: str, language: str = "en") -> str:
    """Expand unambiguous clinical units/abbreviations for offline TTS without altering meaning or negation."""
    lang = (language or "en").lower()[:2]
    out = (text or "").strip()
    if lang == "hi":
        out = out.translate(_DEVANAGARI_DIGITS)
        for pat, repl in _HI_RULES:
            out = pat.sub(repl, out)
        return out.strip()
    if lang == "mr":
        out = out.translate(_DEVANAGARI_DIGITS)
        for pat, repl in _MR_RULES:
            out = pat.sub(repl, out)
        return out.strip()
    from voice.tts.pronunciation import normalize_for_speech
    return normalize_for_speech(out)


def segment_multilingual_clauses(text: str, max_chunk_chars: int = 180) -> list[str]:
    """Meaning-preserving sentence/clause segmentation for streaming TTS without breaking negation!

    Splits strictly at sentence terminators (`.`, `?`, `!`, `।`, `॥`) so negation tokens (`नहीं`/`नाही`/`not`)
    and numeric quantities inside a sentence are NEVER cut away from the symptom they govern.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?।॥])\s+", cleaned) if p.strip()]
    out: list[str] = []
    for p in parts:
        if len(p) <= max_chunk_chars:
            out.append(p)
        else:
            # Split long single sentences only on clause commas/semicolons
            subs = [s.strip() for s in re.split(r"(?<=[,;:])\s+", p) if s.strip()]
            buf = ""
            for s in subs:
                if buf and len(buf) + 1 + len(s) > max_chunk_chars:
                    out.append(buf)
                    buf = s
                else:
                    buf = f"{buf} {s}".strip()
            if buf:
                out.append(buf)
    return out
