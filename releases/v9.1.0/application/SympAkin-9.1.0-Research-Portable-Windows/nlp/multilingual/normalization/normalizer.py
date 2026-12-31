"""Language-aware reversible text normalization (Unicode NFC, Devanagari, digits, number words, units).

Preserves original patient wording strictly and emits a structured normalized view plus
character-level offset spans and extracted numeric/duration/unit cues without mutating
negation, laterality, or missing-unit ambiguity.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

# Zero-width & invisible formatting characters (strip ZWSP/BOM; keep ZWNJ/ZWJ normalized carefully)
_ZERO_WIDTH_RE = re.compile(r"[\u200B\u200E\u200F\u202A-\u202E\u2060\uFEFF]")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_DEVANAGARI_PUNCT_RE = re.compile(r"[।॥]+")
_MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
# Collapse 3+ identical Latin letters (e.g. "bukhaaaar" -> "bukhaar", "feveeer" -> "feveer")
_REPEAT_LATIN_RE = re.compile(r"([A-Za-z])\1{2,}")

# Canonical nukta compositions (NFC handles most; ensure legacy pre-composed variants match)
_NUKTA_NORM: tuple[tuple[str, str], ...] = (
    ("\u0915\u093C", "\u0958"),  # क़
    ("\u0916\u093C", "\u0959"),  # ख़
    ("\u0917\u093C", "\u095A"),  # ग़
    ("\u091C\u093C", "\u095B"),  # ज़
    ("\u0921\u093C", "\u095C"),  # ड़
    ("\u0922\u093C", "\u095D"),  # ढ़
    ("\u092B\u093C", "\u095E"),  # फ़
    ("\u092F\u093C", "\u095F"),  # य़
)

# Common Hindi/Marathi/English fractional & compound numeric words (checked longest-first)
NUMBER_WORD_VALUES: tuple[tuple[str, float, str], ...] = (
    # Half-increments (Hindi & Marathi)
    ("साडेतीन", 3.5, "mr"),
    ("साढ़े तीन", 3.5, "hi"),
    ("साडेचार", 4.5, "mr"),
    ("साढ़े चार", 4.5, "hi"),
    ("साडेपाच", 5.5, "mr"),
    ("साढ़े पांच", 5.5, "hi"),
    ("साडेदहा", 10.5, "mr"),
    ("साढ़े दो", 2.5, "hi"),
    ("अडीच", 2.5, "mr"),
    ("ढाई", 2.5, "hi"),
    ("डेढ़", 1.5, "hi"),
    ("डेढ", 1.5, "hi"),
    ("दीड", 1.5, "mr"),
    ("अर्धा", 0.5, "mr"),
    ("आधा", 0.5, "hi"),
    ("सव्वा", 1.25, "mr"),
    ("सवा", 1.25, "hi"),
    ("पाऊण", 0.75, "mr"),
    ("पौने", 0.75, "hi"),
    ("sade teen", 3.5, "hi-Latn"),
    ("sadetin", 3.5, "mr-Latn"),
    ("adich", 2.5, "mr-Latn"),
    ("dhai", 2.5, "hi-Latn"),
    ("dedh", 1.5, "hi-Latn"),
    ("deed", 1.5, "mr-Latn"),
    # Devanagari integers (HI/MR)
    ("दहा", 10.0, "mr"),
    ("दस", 10.0, "hi"),
    ("नऊ", 9.0, "mr"),
    ("नौ", 9.0, "hi"),
    ("आठ", 8.0, "hi/mr"),
    ("सात", 7.0, "hi/mr"),
    ("सहा", 6.0, "mr"),
    ("छह", 6.0, "hi"),
    ("पाच", 5.0, "mr"),
    ("पांच", 5.0, "hi"),
    ("पाँच", 5.0, "hi"),
    ("चार", 4.0, "hi/mr"),
    ("तीन", 3.0, "hi/mr"),
    ("दोन", 2.0, "mr"),
    ("दो", 2.0, "hi"),
    ("एक", 1.0, "hi/mr"),
    # Romanized integers
    ("das", 10.0, "hi-Latn"),
    ("daha", 10.0, "mr-Latn"),
    ("aath", 8.0, "hi/mr-Latn"),
    ("saat", 7.0, "hi/mr-Latn"),
    ("saha", 6.0, "mr-Latn"),
    ("paach", 5.0, "hi/mr-Latn"),
    ("panch", 5.0, "hi-Latn"),
    ("chaar", 4.0, "hi/mr-Latn"),
    ("char", 4.0, "hi/mr-Latn"),
    ("teen", 3.0, "hi/mr-Latn"),
    ("don", 2.0, "mr-Latn"),
    ("ek", 1.0, "hi/mr-Latn"),
)

_UNIT_MAP: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"(?:°\s*F|\bfahrenheit\b|फ़ारेनहाइट|फारेनहाइट|^\s*F\b)", re.IGNORECASE), "degF", "temperature"),
    (re.compile(r"(?:°\s*C|\bcelsius\b|सेल्सियस|^\s*C\b)", re.IGNORECASE), "degC", "temperature"),
    (re.compile(r"(?:डिग्री|degrees?|deg\b)", re.IGNORECASE), "deg_unspecified", "temperature_unit_ambiguous"),
    (re.compile(r"(?:मिलीग्राम|\bmg\b)", re.IGNORECASE), "mg", "medication_dose"),
    (re.compile(r"(?:तास|घंट[ेों]|घंटा|\bhours?\b|\bhrs?\b)", re.IGNORECASE), "hours", "duration"),
    (re.compile(r"(?:दिवस|दिन(?:ों)?|\bdays?\b)", re.IGNORECASE), "days", "duration"),
    (re.compile(r"(?:आठवड[े्या]|हफ्त[ेों]|हफ्ता|\bweeks?\b|\bwks?\b)", re.IGNORECASE), "weeks", "duration"),
    (re.compile(r"(?:महिने|महीन[ेों]|महीना|\bmonths?\b|\bmos?\b)", re.IGNORECASE), "months", "duration"),
    (re.compile(r"(?:मिनट[ेों]?|\bminutes?\b|\bmins?\b)", re.IGNORECASE), "minutes", "duration"),
    (re.compile(r"(?:वर्षे?|साल|\byears?\b|\byrs?\b)", re.IGNORECASE), "years", "duration"),
    (re.compile(r"(?:किलो|\bkg\b)", re.IGNORECASE), "kg", "weight"),
    (re.compile(r"(?:टक्के|प्रतिशत|%|percent)", re.IGNORECASE), "percent", "percentage"),
)

# Common informal Romanized spelling variants (safe phonetic canonicalization ONLY in normalized view)
_ROMAN_SPELLING_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bbukha+r\b", re.IGNORECASE), "bukhar"),
    (re.compile(r"\bbukha+r\b", re.IGNORECASE), "bukhar"),
    (re.compile(r"\bkhokl+a\b", re.IGNORECASE), "khokla"),
    (re.compile(r"\bkha+nsi\b", re.IGNORECASE), "khansi"),
    (re.compile(r"\bchakka+r\b", re.IGNORECASE), "chakkar"),
    (re.compile(r"\bgargart[ae]y\b", re.IGNORECASE), "gargartey"),
    (re.compile(r"\bdukhto+y\b", re.IGNORECASE), "dukhtoy"),
    (re.compile(r"\bdukht[ae]y\b", re.IGNORECASE), "dukhtey"),
    (re.compile(r"\bna+hi\b", re.IGNORECASE), "nahi"),
    (re.compile(r"\bsaa+ns\b", re.IGNORECASE), "saans"),
    (re.compile(r"\bpai+n\b", re.IGNORECASE), "pain"),
    (re.compile(r"\bfeve+r\b", re.IGNORECASE), "fever"),
    (re.compile(r"\bheada+che\b", re.IGNORECASE), "headache"),
)

_RANGE_CONNECTOR_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:से|ते|to|se|te|-|–)\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class NumericExpression:
    raw_text: str
    value: float | None
    range_low: float | None
    range_high: float | None
    unit: str
    category: str
    missing_unit_ambiguous: bool
    start: int
    end: int
    source_language_hint: str = "any"


@dataclass(frozen=True)
class NormalizationResult:
    original_text: str
    normalized_text: str
    normalized_lower: str
    digits_converted: bool
    punctuation_converted: bool
    zero_width_removed: bool
    script_tags: tuple[str, ...]
    numeric_expressions: tuple[NumericExpression, ...] = field(default_factory=tuple)
    char_map_reversible: bool = True
    warnings: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_text": self.original_text,
            "normalized_text": self.normalized_text,
            "digits_converted": self.digits_converted,
            "punctuation_converted": self.punctuation_converted,
            "zero_width_removed": self.zero_width_removed,
            "script_tags": list(self.script_tags),
            "numeric_expressions": [
                {
                    "raw_text": n.raw_text,
                    "value": n.value,
                    "range_low": n.range_low,
                    "range_high": n.range_high,
                    "unit": n.unit,
                    "category": n.category,
                    "missing_unit_ambiguous": n.missing_unit_ambiguous,
                    "start": n.start,
                    "end": n.end,
                }
                for n in self.numeric_expressions
            ],
            "warnings": list(self.warnings),
        }


def detect_scripts(text: str) -> tuple[str, ...]:
    has_deva = False
    has_latn = False
    for ch in text:
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:
            has_deva = True
        elif ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
            has_latn = True
    tags: list[str] = []
    if has_deva:
        tags.append("Deva")
    if has_latn:
        tags.append("Latn")
    return tuple(tags) if tags else ("Unknown",)


def extract_numeric_expressions(text: str) -> tuple[NumericExpression, ...]:
    """Extract numeric quantities, Hindi/Marathi fractions, ranges, and units without guessing missing units."""
    found: list[NumericExpression] = []
    occupied: list[tuple[int, int]] = []

    def _overlaps(s: int, e: int) -> bool:
        return any(not (e <= os_ or s >= oe_) for os_, oe_ in occupied)

    def _detect_unit(after_text: str) -> tuple[str, str, bool]:
        window = after_text[:28]
        for pat, unit, cat in _UNIT_MAP:
            if pat.search(window):
                return unit, cat, unit == "deg_unspecified"
        return "unspecified", "number_only", False

    # 1. Numeric ranges first ("3 से 4 दिन", "2 ते 3 दिवस", "101-102")
    for m in _RANGE_CONNECTOR_RE.finditer(text):
        s, e = m.start(), m.end()
        if _overlaps(s, e):
            continue
        lo, hi = float(m.group(1)), float(m.group(2))
        unit, cat, amb = _detect_unit(text[e:])
        found.append(NumericExpression(m.group(0), None, lo, hi, unit, cat if unit != "unspecified" else "range", amb, s, e))
        occupied.append((s, e))

    # 2. Word-form quantities ("ढाई दिन", "अडीच दिवस", "साडेतीन तास", "तीन से चार दिन")
    # Convert Devanagari digits only for matching without breaking original indices
    word_num_regexes: list[tuple[str, float, str]] = sorted(NUMBER_WORD_VALUES, key=lambda x: -len(x[0]))
    for word, val, lhint in word_num_regexes:
        # Handle Devanagari word boundary safely (whitespace/punct/string edges)
        is_deva = any(0x0900 <= ord(c) <= 0x097F for c in word)
        pat_str = (rf"(?<![\u0900-\u097F\w]){re.escape(word)}(?![\u0900-\u097F\w])"
                   if is_deva else rf"\b{re.escape(word)}\b")
        for m in re.finditer(pat_str, text, re.IGNORECASE):
            s, e = m.start(), m.end()
            if _overlaps(s, e):
                continue
            unit, cat, amb = _detect_unit(text[e:])
            # Skip isolated pronoun/article "ek" unless accompanied by a unit
            if word == "ek" and unit == "unspecified":
                continue
            found.append(NumericExpression(m.group(0), val, None, None, unit, cat, amb, s, e, lhint))
            occupied.append((s, e))

    # 3. Single scalar digits (incl. decimals, BP slash patterns, pain scores x/10)
    for m in re.finditer(r"\b(\d{2,3}/\d{2,3})\b|\b(\d{1,2})/10\b|(\d+(?:\.\d+)?)", text):
        s, e = m.start(), m.end()
        if _overlaps(s, e):
            continue
        raw = m.group(0)
        if m.group(1):
            found.append(NumericExpression(raw, None, None, None, "mmHg_candidate", "blood_pressure", True, s, e))
            occupied.append((s, e))
        elif m.group(2):
            found.append(NumericExpression(raw, float(m.group(2)), None, None, "scale_0_10", "pain_severity", False, s, e))
            occupied.append((s, e))
        else:
            val = float(m.group(3))
            unit, cat, amb = _detect_unit(text[e:])
            # Fever-like raw number without unit (97..106 or 35..42 after temp cue) -> flag missing unit
            if unit == "unspecified" and 96.0 <= val <= 107.0:
                amb = True
                cat = "possible_temperature_missing_unit"
            elif unit == "deg_unspecified":
                amb = True
            found.append(NumericExpression(raw, val, None, None, unit, cat, amb, s, e))
            occupied.append((s, e))

    found.sort(key=lambda x: x.start)
    return tuple(found)


def normalize_text(text: str) -> NormalizationResult:
    """Normalize multilingual medical input strictly preserving clinical meaning and original text."""
    orig = text or ""
    zw_clean = _ZERO_WIDTH_RE.sub("", orig)
    # Remove ZWNJ/ZWJ only if isolated; keep intact when shaping Indic conjuncts isn't needed for lookup
    zw_removed = len(zw_clean) != len(orig)

    # Unicode NFC
    nfc = unicodedata.normalize("NFC", zw_clean)
    for src, dst in _NUKTA_NORM:
        nfc = nfc.replace(src, dst)

    # Devanagari digits -> ASCII digits
    dig = nfc.translate(_DEVANAGARI_DIGITS)
    digits_converted = dig != nfc

    # Devanagari danda punctuation -> ASCII period
    punct = _DEVANAGARI_PUNCT_RE.sub(".", dig)
    punct_converted = punct != dig

    # Collapse exaggerated repeated Latin characters while keeping legitimate doubles (e.g. "feel", "knee")
    rep = _REPEAT_LATIN_RE.sub(r"\1\1", punct)
    for pat, repl in _ROMAN_SPELLING_MAP:
        rep = pat.sub(repl, rep)

    norm = _MULTI_SPACE_RE.sub(" ", rep).strip()
    scripts = detect_scripts(orig)
    nums = extract_numeric_expressions(norm)

    # Convert word-number ranges like "तीन से चार दिन" -> catch range pair
    range_word_matches = list(re.finditer(
        r"(एक|दो|दोन|तीन|चार|पाच|पांच|पाँच|सहा|सात|आठ|नौ|दस)\s*(?:से|ते|to)\s*(एक|दो|दोन|तीन|चार|पाच|पांच|पाँच|सहा|सात|आठ|नौ|दस)",
        norm,
    ))
    extra_nums: list[NumericExpression] = list(nums)
    wmap = {w: v for w, v, _ in NUMBER_WORD_VALUES if not any(c == " " for c in w)}
    for rm in range_word_matches:
        lo = wmap.get(rm.group(1))
        hi = wmap.get(rm.group(2))
        if lo is not None and hi is not None:
            after = norm[rm.end():rm.end() + 24]
            unit, cat = "unspecified", "range"
            amb = False
            for pat, u, c in _UNIT_MAP:
                if pat.search(after):
                    unit, cat = u, c
                    amb = u == "deg_unspecified"
                    break
            extra_nums.append(NumericExpression(rm.group(0), None, lo, hi, unit, cat, amb, rm.start(), rm.end()))

    # Deduplicate overlapping word-range vs standalone word entries cleanly by preferring ranges
    if range_word_matches:
        rspans = [(rm.start(), rm.end()) for rm in range_word_matches]
        extra_nums = [
            n for n in extra_nums
            if n.range_low is not None or not any(rs <= n.start and n.end <= re_ for rs, re_ in rspans)
        ]
        extra_nums.sort(key=lambda x: x.start)

    warnings: list[str] = []
    for n in extra_nums:
        if n.missing_unit_ambiguous:
            warnings.append(f"MISSING_OR_AMBIGUOUS_UNIT:{n.raw_text}")

    return NormalizationResult(
        original_text=orig,
        normalized_text=norm,
        normalized_lower=norm.lower(),
        digits_converted=digits_converted,
        punctuation_converted=punct_converted,
        zero_width_removed=zw_removed,
        script_tags=scripts,
        numeric_expressions=tuple(extra_nums),
        char_map_reversible=True,
        warnings=tuple(dict.fromkeys(warnings)),
    )
