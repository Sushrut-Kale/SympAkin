from __future__ import annotations

import re

# Safe spoken pronunciation expansion preserving underlying clinical meaning strictly.
_PRONUNCIATION_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bDDXPlus\b", re.IGNORECASE), "D D X Plus"),
    (re.compile(r"\bSympAkin\b", re.IGNORECASE), "Simp Akin"),
    (re.compile(r"\bEIG\b"), "expected information gain"),
    (re.compile(r"\bSOB\b"), "shortness of breath"),
    (re.compile(r"\bBP\b"), "blood pressure"),
    (re.compile(r"\bHR\b"), "heart rate"),
    (re.compile(r"\b(\d+)\s*bpm\b", re.IGNORECASE), r"\1 beats per minute"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*mg\b", re.IGNORECASE), r"\1 milligrams"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*°F\b"), r"\1 degrees Fahrenheit"),
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*°C\b"), r"\1 degrees Celsius"),
    (re.compile(r"\b(\d+)/10\b"), r"\1 out of 10"),
    (re.compile(r"\s+"), " "),
)


def normalize_for_speech(text: str) -> str:
    """
    Normalize medical abbreviations, units, and numeric scales for clear offline speech synthesis.
    Never modifies displayed UI text or alters clinical meaning.
    """
    out = (text or "").strip()
    for pat, repl in _PRONUNCIATION_RULES:
        out = pat.sub(repl, out)
    return out.strip()


def segment_sentences(text: str) -> list[str]:
    """Split normalized speech text cleanly at natural sentence boundaries without chopping decimals/abbreviations."""
    cleaned = normalize_for_speech(text)
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    return [p.strip() for p in parts if p.strip()]
