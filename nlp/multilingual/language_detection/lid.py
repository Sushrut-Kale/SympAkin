"""Local Language & Script Identification (document, utterance, clause, and token levels).

Supports:
- English (en)
- Hindi (hi - Devanagari or Romanized)
- Marathi (mr - Devanagari or Romanized)
- Hinglish / Hindi-English code-switch (hi-en)
- Marathi-English code-switch (mr-en)
- Mixed script / ambiguous / unknown

Crucially does NOT rely solely on Devanagari script (Hindi and Marathi share Devanagari!).
Uses Marathi-unique characters (ळ, ऱ), morphological suffixes, high-discriminative function
words, and confidence-aware tie-breaking against explicit user language preference.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from nlp.multilingual.normalization.normalizer import detect_scripts, normalize_text

# Distinctively Marathi Devanagari markers vs Hindi Devanagari markers
_MR_UNIQUE_CHARS = frozenset({"ळ"})  # retroflex lateral approximant common in Marathi

_MR_DEVA_TOKENS: frozenset[str] = frozenset({
    "मला", "माझा", "माझी", "माझे", "माझ्या", "तुम्हाला", "आहे", "नाही", "नाहीये",
    "पण", "आणि", "मध्ये", "होतेय", "होतंय", "होतोय", "दुखतंय", "दुखतोय", "दुखतेय",
    "दुखत", "येतेय", "येतंय", "येतोय", "येत", "वाटतोय", "वाटतंय", "वाटतेय", "वाटते",
    "लागतेय", "लागतंय", "झालं", "झाला", "झाली", "झाले", "गेल्या", "कालपासून",
    "आला", "आली", "आलो", "गरगरतंय", "गरगरते", "जळजळ", "मळमळ", "धाप", "छातीत",
    "पोटात", "डोकं", "डोके", "खोकला", "ताप", "घशात", "उजवा", "उजव्या", "डावा", "डाव्या",
    "दोन्ही", "तास", "दिवस", "आठवडा", "आठवड्यापासून", "कदाचित", "माहीत", "नक्की",
    "आठवत", "सांगता", "आईला", "वडिलांना", "बाळाला", "आजोबांना", "होता", "होती",
    "हवा", "पाहिजे", "करा", "थांबा", "पुन्हा", "सांगा", "अडीच", "दीड", "साडेतीन", "ते",
    "दोन", "कधीपासून", "किती", "हो", "नाहीत", "जडपणा", "खूप", "अजून", "सकाळपासून",
    "रात्री", "कमी", "जास्त", "घ्या", "घेतो", "घेते", "होऊ", "शकते", "शकतं", "माझ",
})

_HI_DEVA_TOKENS: frozenset[str] = frozenset({
    "मुझे", "मेरा", "मेरी", "मेरे", "मेरी", "आपको", "है", "हैं", "हूँ", "हूं", "था", "थी", "थे",
    "नहीं", "नही", "लेकिन", "मगर", "और", "में", "से", "को", "का", "की", "के", "रहा", "रही", "रहे",
    "हो", "रहा", "होती", "होता", "लग", "लगता", "लगती", "आ", "रहे", "आया", "आई", "गया", "गई",
    "दर्द", "सिर", "सिरदर्द", "सीने", "सांस", "लेने", "तकलीफ", "भारीपन", "जलन", "उल्टी",
    "चक्कर", "बुखार", "खांसी", "खाँसी", "जुकाम", "थकान", "कमजोरी", "सूजन", "खुजली",
    "बायां", "बायें", "बाया", "दायां", "दायें", "दाया", "दोनों", "घंटे", "घंटों", "दिन", "दिनों",
    "हफ्ते", "महीने", "शायद", "पता", "ठीक", "याद", "सकता", "सकती", "पिताजी", "माताजी",
    "बच्चे", "कल", "परसों", "अभी", "बहुत", "थोड़ा", "ढाई", "डेढ़", "हां", "हाँ", "जी",
    "बताइए", "रोको", "रुको", "दोबारा", "फिर", "कब", "कितना", "कितने", "कैसा", "कैसी",
    "क्यों", "क्या", "मेहसूस", "महसूस", "पेट", "गले", "हाथ", "पैर", "छाती", "हूं", "कर",
    "अगर", "हुआ", "तो", "पिछले", "साल", "घबराहट", "चला",
})

_MR_LATN_TOKENS: frozenset[str] = frozenset({
    "mala", "majha", "majhi", "majhe", "majhya", "mazha", "maza", "tula", "tumhala",
    "ahe", "aahe", "nahi", "naahi", "nahiye", "pan", "aani", "ani", "madhe", "madhye",
    "dukhtoy", "dukhtey", "dukhtay", "dukhat", "yetey", "yetoy", "yetay", "vatat",
    "vattoy", "vattey", "lagtey", "lagtoy", "hotey", "hotoy", "hotay", "zhala", "zala",
    "jhala", "jhali", "gelya", "kaalpasun", "taap", "khokla", "doka", "doke", "chhatit",
    "potat", "gargartey", "gargartay", "jaljal", "malmal", "dhaap", "ujva", "ujvya",
    "ujava", "dava", "davya", "daava", "donhi", "taas", "divas", "diwas", "aathavda",
    "kadachit", "mahit", "nakki", "aathvat", "aaila", "vadilanna", "hota", "hoti",
    "adich", "deed", "sadetin", "don", "te", "kiti", "kadhhi", "kadhi", "thamba",
    "punha", "sanga", "ho", "hoil", "khup", "ajun", "sakalpasun",
})

_HI_LATN_TOKENS: frozenset[str] = frozenset({
    "mujhe", "mujhko", "mera", "meri", "mere", "aapko", "hai", "hain", "hun", "hoon",
    "tha", "thi", "nahi", "nahin", "lekin", "magar", "par", "aur", "mein", "me", "se",
    "ko", "ka", "ki", "ke", "raha", "rahi", "rahe", "ho", "hota", "hoti", "lag", "aa",
    "gaya", "gayi", "dard", "sir", "sirdard", "seene", "sine", "saans", "sans", "lene",
    "takleef", "taklif", "dikkat", "bharipan", "jalan", "ulti", "chakkar", "bukhar",
    "bukhaar", "khansi", "khaansi", "jukam", "zukam", "thakan", "kamjori", "sujan",
    "khujli", "bayan", "baaya", "dayan", "daaya", "dono", "ghante", "din", "dinon",
    "hafte", "mahine", "shayad", "pata", "theek", "thik", "yaad", "sakta", "sakti",
    "pitaji", "mataji", "kal", "abhi", "bahut", "thoda", "dhai", "dedh", "haan", "han",
    "batao", "bataiye", "ruko", "roko", "dobara", "kab", "kitna", "kitne", "kaisa",
    "kyun", "kya", "pet", "gale", "haath", "pair", "chhati", "agar", "hua", "toh",
})

_EN_TOKENS: frozenset[str] = frozenset({
    "i", "me", "my", "have", "has", "had", "am", "is", "are", "was", "were", "no", "not",
    "don't", "dont", "without", "but", "and", "or", "since", "for", "from", "with", "in",
    "on", "at", "the", "a", "an", "to", "of", "feel", "feeling", "pain", "fever", "cough",
    "headache", "chest", "shortness", "breath", "breathing", "difficulty", "nausea",
    "vomiting", "dizziness", "dizzy", "swelling", "rash", "itching", "burning", "stomach",
    "throat", "left", "right", "both", "upper", "lower", "front", "back", "hand", "arm",
    "leg", "foot", "knee", "shoulder", "head", "eye", "days", "day", "hours", "hour",
    "weeks", "week", "yesterday", "today", "maybe", "perhaps", "unknown", "sure", "remember",
    "yes", "stop", "pause", "resume", "repeat", "summary", "please", "thank", "you", "help",
    "doctor", "body", "map", "notes", "heart", "pressure", "diabetes", "asthma", "severe",
    "mild", "moderate", "worse", "better", "father", "mother", "family", "last", "year",
    "what", "why", "how", "when", "does", "do", "can", "it", "this", "that", "there",
    "bleeding", "blood", "unconscious", "seizure", "paralysis", "cold", "runny", "nose",
    "wheezing", "fatigue", "weakness", "numbness", "tingling", "stiffness", "diarrhea",
})

# Marathi morphological suffixes in Devanagari
_MR_SUFFIX_RE = re.compile(r"(?:तंय|तोय|तेय|तात|तसे|तील|पासून|साठी|मध्ये|आहे|नाही|झालं|झाली|आला|आली|लागत|वाटत)$")
_HI_SUFFIX_RE = re.compile(r"(?:ता|ती|ते|रहा|रही|रहे|नहीं|हैं|हूँ|वाला|वाली|वाले|के|की|का|में)$")

_TOKEN_RE = re.compile(r"[\u0900-\u097F]+|[A-Za-z][A-Za-z'-]*|\d+")
_CLAUSE_SPLIT_RE = re.compile(r"[,;!?।\.]+|\s+(?:but|and|लेकिन|मगर|और|पण|आणि|lekin|pan)\s+", re.IGNORECASE)


@dataclass(frozen=True)
class TokenLang:
    token: str
    lang: str  # en | hi | mr | hi/mr | num | unk
    script: str


@dataclass(frozen=True)
class ClauseLang:
    text: str
    language: str
    confidence: float
    script: str


@dataclass(frozen=True)
class LanguageIdResult:
    language: str  # en | hi | mr | hi-en | mr-en | mixed | ambiguous | unknown
    primary_indic: str | None  # hi | mr | None
    script: str  # Latn | Deva | Mixed | Unknown
    code_switch_detected: bool
    is_romanized: bool
    confidence: float
    scores: dict[str, float]
    ambiguous: bool
    clauses: tuple[ClauseLang, ...] = field(default_factory=tuple)
    tokens: tuple[TokenLang, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "primary_indic": self.primary_indic,
            "script": self.script,
            "code_switch_detected": self.code_switch_detected,
            "is_romanized": self.is_romanized,
            "confidence": round(self.confidence, 4),
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "ambiguous": self.ambiguous,
            "clauses": [
                {"text": c.text, "language": c.language, "confidence": round(c.confidence, 3), "script": c.script}
                for c in self.clauses
            ],
        }


def _classify_token(tok: str) -> TokenLang:
    if tok.isdigit():
        return TokenLang(tok, "num", "Digit")
    has_deva = any(0x0900 <= ord(c) <= 0x097F for c in tok)
    if has_deva:
        in_mr = tok in _MR_DEVA_TOKENS
        in_hi = tok in _HI_DEVA_TOKENS
        if any(c in _MR_UNIQUE_CHARS for c in tok):
            return TokenLang(tok, "mr", "Deva")
        if in_mr and not in_hi:
            return TokenLang(tok, "mr", "Deva")
        if in_hi and not in_mr:
            return TokenLang(tok, "hi", "Deva")
        if in_mr and in_hi:
            return TokenLang(tok, "hi/mr", "Deva")
        if _MR_SUFFIX_RE.search(tok) and not tok.endswith(("में", "हूँ", "हैं", "नहीं")):
            return TokenLang(tok, "mr", "Deva")
        if _HI_SUFFIX_RE.search(tok):
            return TokenLang(tok, "hi", "Deva")
        return TokenLang(tok, "hi/mr", "Deva")

    low = tok.lower()
    in_en = low in _EN_TOKENS
    in_mr_l = low in _MR_LATN_TOKENS
    in_hi_l = low in _HI_LATN_TOKENS
    if in_mr_l and not in_hi_l and not in_en:
        return TokenLang(tok, "mr", "Latn")
    if in_hi_l and not in_mr_l and not in_en:
        return TokenLang(tok, "hi", "Latn")
    if in_en and not in_mr_l and not in_hi_l:
        return TokenLang(tok, "en", "Latn")
    if in_mr_l and in_hi_l:
        return TokenLang(tok, "hi/mr", "Latn")
    if in_en:
        return TokenLang(tok, "en", "Latn")
    # Suffix hints for OOV Romanized Marathi verbs
    if re.search(r"(?:toy|tey|tay|pasun|madhye|madhe|anna|sathi)$", low) and len(low) >= 5:
        return TokenLang(tok, "mr", "Latn")
    return TokenLang(tok, "unk", "Latn")


def _score_tokens(toks: list[TokenLang]) -> tuple[float, float, float, int, int]:
    en_s = hi_s = mr_s = 0.0
    deva_cnt = latn_cnt = 0
    for tl in toks:
        if tl.script == "Deva":
            deva_cnt += 1
        elif tl.script == "Latn":
            latn_cnt += 1
        if tl.lang == "en":
            en_s += 1.0
        elif tl.lang == "hi":
            hi_s += 1.35 if tl.script == "Deva" else 1.15
        elif tl.lang == "mr":
            mr_s += 1.45 if tl.script == "Deva" else 1.25
        elif tl.lang == "hi/mr":
            hi_s += 0.35
            mr_s += 0.35
        # Character-level bonus for Marathi-unique ळ
        if tl.script == "Deva" and "ळ" in tl.token:
            mr_s += 1.8
    return en_s, hi_s, mr_s, deva_cnt, latn_cnt


def detect_language(
    text: str,
    user_preference: str | None = None,
) -> LanguageIdResult:
    """Identify language, script, code-switching, and Romanization at utterance, clause, and token levels."""
    norm = normalize_text(text)
    raw = norm.normalized_text
    if not raw:
        return LanguageIdResult("unknown", None, "Unknown", False, False, 0.0, {"en": 0.0, "hi": 0.0, "mr": 0.0}, True)

    scripts = detect_scripts(raw)
    script_label = "Mixed" if len(scripts) > 1 else scripts[0]

    raw_tokens = _TOKEN_RE.findall(raw)
    tok_objs = [_classify_token(t) for t in raw_tokens]
    en_s, hi_s, mr_s, deva_cnt, latn_cnt = _score_tokens(tok_objs)

    # Apply subtle preference tie-breaker ONLY for ambiguous shared-script cases (never overrides strong evidence)
    pref = (user_preference or "AUTO").upper()
    if pref == "MARATHI" and abs(mr_s - hi_s) < 0.8 and (deva_cnt > 0 or mr_s > 0 or hi_s > 0):
        mr_s += 0.45
    elif pref == "HINDI" and abs(hi_s - mr_s) < 0.8 and (deva_cnt > 0 or hi_s > 0 or mr_s > 0):
        hi_s += 0.45
    elif pref == "ENGLISH" and en_s == hi_s == mr_s == 0 and latn_cnt > 0:
        en_s += 0.45

    total = en_s + hi_s + mr_s
    if total <= 0.0:
        if deva_cnt > 0:
            # Devanagari script with no decisive marker -> genuinely ambiguous between hi and mr
            hint = "mr" if pref == "MARATHI" else ("hi" if pref == "HINDI" else "ambiguous")
            return LanguageIdResult(hint, None if hint == "ambiguous" else hint, script_label, False, False, 0.38,
                                    {"en": 0.05, "hi": 0.47, "mr": 0.48}, True, (), tuple(tok_objs))
        return LanguageIdResult("unknown", None, script_label, False, False, 0.15,
                                {"en": 0.34, "hi": 0.33, "mr": 0.33}, True, (), tuple(tok_objs))

    scores = {"en": en_s / total, "hi": hi_s / total, "mr": mr_s / total}
    has_deva = deva_cnt > 0
    has_latn_word = any(t.script == "Latn" and t.lang != "num" for t in tok_objs)
    has_en_tok = any(t.lang == "en" for t in tok_objs)
    has_hi_tok = any(t.lang == "hi" for t in tok_objs)
    has_mr_tok = any(t.lang == "mr" for t in tok_objs)

    # Detect genuine code-switching (English + Indic tokens OR Devanagari + non-numeric English words)
    is_romanized = (not has_deva) and has_latn_word and (has_hi_tok or has_mr_tok or scores["hi"] + scores["mr"] > 0.38)
    code_switch = False
    if has_deva and has_latn_word and en_s >= 1.0:
        code_switch = True
    elif has_en_tok and (has_hi_tok or has_mr_tok):
        if scores["en"] >= 0.14 and (scores["hi"] >= 0.14 or scores["mr"] >= 0.14):
            code_switch = True

    primary_indic: str | None = None
    ambiguous = False
    if code_switch:
        if mr_s > hi_s + 0.15:
            lang = "mr-en"
            primary_indic = "mr"
        elif hi_s > mr_s + 0.15:
            lang = "hi-en"
            primary_indic = "hi"
        else:
            lang = "mr-en" if pref == "MARATHI" else ("hi-en" if pref == "HINDI" else "mixed")
            primary_indic = "mr" if lang == "mr-en" else ("hi" if lang == "hi-en" else None)
            ambiguous = lang == "mixed"
        conf = max(0.55, min(0.95, 0.50 + 0.45 * abs(mr_s - hi_s) / max(1.0, total)))
    elif scores["en"] >= 0.65 and not has_deva:
        lang = "en"
        conf = min(0.99, scores["en"])
    elif mr_s > hi_s and scores["mr"] >= 0.40:
        if abs(mr_s - hi_s) < 0.25:
            ambiguous = True
            conf = 0.52
        else:
            conf = min(0.98, max(0.55, scores["mr"]))
        lang = "mr"
        primary_indic = "mr"
    elif hi_s >= mr_s and scores["hi"] >= 0.40:
        if abs(hi_s - mr_s) < 0.25 and not has_hi_tok:
            ambiguous = True
            conf = 0.50
        else:
            conf = min(0.98, max(0.55, scores["hi"]))
        lang = "hi"
        primary_indic = "hi"
    else:
        lang = "ambiguous"
        ambiguous = True
        conf = max(scores.values())

    # Clause-level segmentation for mixed-language analysis
    clause_texts = [c.strip() for c in _CLAUSE_SPLIT_RE.split(raw) if c.strip()]
    clauses: list[ClauseLang] = []
    for ct in clause_texts:
        ctoks = [_classify_token(t) for t in _TOKEN_RE.findall(ct)]
        ce, ch, cm, cd, cl = _score_tokens(ctoks)
        csum = ce + ch + cm
        cscr = "Mixed" if (cd > 0 and cl > 0) else ("Deva" if cd > 0 else "Latn")
        if csum <= 0:
            clauses.append(ClauseLang(ct, "unknown", 0.2, cscr))
        elif cm > ch and cm >= ce:
            clauses.append(ClauseLang(ct, "mr", cm / csum, cscr))
        elif ch >= cm and ch >= ce:
            clauses.append(ClauseLang(ct, "hi", ch / csum, cscr))
        else:
            clauses.append(ClauseLang(ct, "en", ce / csum, cscr))

    return LanguageIdResult(
        language=lang,
        primary_indic=primary_indic,
        script=script_label,
        code_switch_detected=code_switch,
        is_romanized=is_romanized,
        confidence=conf,
        scores=scores,
        ambiguous=ambiguous,
        clauses=tuple(clauses),
        tokens=tuple(tok_objs),
    )
