"""Local Romanized Hindi/Marathi <-> Devanagari Transliteration Engine.

Uses:
1. Curated medical Romanized -> Devanagari lexicon (unambiguous medical terms & function words)
2. Authentic ai4bharat/Aksharantar (hin/mar) extracted dictionary index (if present on disk)
3. Deterministic phonetic fallback (preserves embedded English medical terms intact!)

Never silently overwrites original patient text; emits candidate transliterations & ambiguity flags.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nlp.multilingual.language_detection.lid import _EN_TOKENS

ROOT = Path(r"S:\SympAkin")
INDEX_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "indexes"

# High-precision medical & clinical function-word lexicon (Hindi & Marathi)
CURATED_ROMAN_TO_DEVA_HI: dict[str, list[str]] = {
    "mujhe": ["मुझे"], "mujhko": ["मुझको"], "mera": ["मेरा"], "meri": ["मेरी"], "mere": ["मेरे"],
    "hai": ["है"], "hain": ["हैं"], "hoon": ["हूँ"], "hun": ["हूँ"], "nahi": ["नहीं"], "nahin": ["नहीं"],
    "lekin": ["लेकिन"], "aur": ["और"], "par": ["पर"], "mein": ["में"], "me": ["में"], "se": ["से"],
    "ko": ["को"], "ka": ["का"], "ki": ["की"], "ke": ["के"], "ho": ["हो"], "raha": ["रहा"],
    "rahi": ["रही"], "rahe": ["रहे"], "aa": ["आ"], "aaya": ["आया"], "gaya": ["गया"],
    "bukhar": ["बुखार"], "bukhaar": ["बुखार"], "taap": ["ताप"], "khansi": ["खांसी"], "khaansi": ["खांसी"],
    "sir": ["सिर"], "sirdard": ["सिरदर्द"], "dard": ["दर्द"], "chakkar": ["चक्कर"],
    "saans": ["सांस"], "sans": ["सांस"], "lene": ["लेने"], "dikkat": ["दिक्कत"], "takleef": ["तकलीफ"],
    "taklif": ["तकलीफ"], "seene": ["सीने"], "sine": ["सीने"], "chhati": ["छाती"], "bharipan": ["भारीपन"],
    "pet": ["पेट"], "jalan": ["जलन"], "ulti": ["उल्टी"], "matli": ["मतली"], "dast": ["दस्त"],
    "thakan": ["थकान"], "kamjori": ["कमजोरी"], "sujan": ["सूजन"], "khujli": ["खुजली"],
    "gale": ["गले"], "jukam": ["जुकाम"], "zukam": ["जुकाम"], "bechaini": ["बेचैनी"], "pasina": ["पसीना"],
    "bayan": ["बायां"], "baaya": ["बायां"], "dayan": ["दायां"], "daaya": ["दायां"], "dono": ["दोनों"],
    "haath": ["हाथ"], "pair": ["पैर"], "ghutna": ["घुटने"], "kandha": ["कंधा"], "kamar": ["कमर"],
    "kal": ["कल"], "aaj": ["आज"], "abhi": ["अभी"], "bahut": ["बहुत"], "thoda": ["थोड़ा"],
    "din": ["दिन"], "dinon": ["दिनों"], "ghante": ["घंटे"], "hafte": ["हफ्ते"], "dhai": ["ढाई"],
    "dedh": ["डेढ़"], "teen": ["तीन"], "char": ["चार"], "chaar": ["चार"], "paach": ["पांच"],
    "shayad": ["शायद"], "pata": ["पता"], "yaad": ["याद"], "theek": ["ठीक"], "thik": ["ठीक"],
    "pitaji": ["पिताजी"], "mataji": ["माताजी"], "maa": ["माँ"], "papa": ["पापा"], "agar": ["अगर"],
    "haan": ["हाँ"], "han": ["हाँ"], "madhumeh": ["मधुमेह"], "khoon": ["खून"], "behosh": ["बेहोश"],
}

CURATED_ROMAN_TO_DEVA_MR: dict[str, list[str]] = {
    "mala": ["मला"], "majha": ["माझा"], "majhi": ["माझी"], "majhe": ["माझे"], "majhya": ["माझ्या"],
    "ahe": ["आहे"], "aahe": ["आहे"], "nahi": ["नाही"], "naahi": ["नाही"], "nahiye": ["नाहीये"],
    "pan": ["पण"], "aani": ["आणि"], "ani": ["आणि"], "madhe": ["मध्ये"], "madhye": ["मध्ये"],
    "taap": ["ताप"], "khokla": ["खोकला"], "doka": ["डोकं"], "doke": ["डोके"],
    "dukhtoy": ["दुखतोय"], "dukhtey": ["दुखतेय"], "dukhtay": ["दुखतंय"], "dukhat": ["दुखत"],
    "chakkar": ["चक्कर"], "yetey": ["येतेय"], "yetoy": ["येतोय"], "yetay": ["येतंय"], "yet": ["येत"],
    "gargartey": ["गरगरतंय"], "gargartay": ["गरगरतंय"], "dhaap": ["धाप"], "lagtey": ["लागतेय"],
    "chhatit": ["छातीत"], "jadpana": ["जडपणा"], "vattoy": ["वाटतोय"], "vattey": ["वाटतेय"],
    "potat": ["पोटात"], "jaljal": ["जळजळ"], "hotey": ["होतेय"], "hotoy": ["होतोय"], "hotay": ["होतंय"],
    "malmal": ["मळमळ"], "ulti": ["उलटी"], "dast": ["जुलाब"], "julab": ["जुलाब"],
    "sardi": ["सर्दी"], "thakva": ["थकवा"], "suj": ["सूज"], "khaj": ["खाज"], "ghashat": ["घशात"],
    "ujva": ["उजवा"], "ujvya": ["उजव्या"], "dava": ["डावा"], "davya": ["डाव्या"], "donhi": ["दोन्ही"],
    "haat": ["हात"], "paay": ["पाय"], "pay": ["पाय"], "khanda": ["खांदा"], "kambar": ["कंबर"],
    "goodghe": ["गुडघे"], "gudgha": ["गुडघा"], "chaati": ["छाती"], "kal": ["काल"], "kaal": ["काल"],
    "aaj": ["आज"], "taas": ["तास"], "divas": ["दिवस"], "diwas": ["दिवस"], "aathavda": ["आठवडा"],
    "adich": ["अडीच"], "deed": ["दीड"], "sadetin": ["साडेतीन"], "don": ["दोन"], "teen": ["तीन"],
    "te": ["ते"], "kadachit": ["कदाचित"], "mahit": ["माहीत"], "nakki": ["नक्की"], "aathvat": ["आठवत"],
    "aaila": ["आईला"], "vadilanna": ["वडिलांना"], "aala": ["आला"], "hota": ["होता"], "hoti": ["होती"],
    "gelya": ["गेल्या"], "varshi": ["वर्षी"], "rakta": ["रक्त"], "beshuddh": ["बेशुद्ध"], "ho": ["हो"],
}

# English clinical words kept in Latin script during mixed-language transliteration
_KEEP_ENGLISH_CLINICAL: frozenset[str] = _EN_TOKENS | frozenset({
    "bp", "hr", "spo2", "ecg", "ct", "mri", "cbc", "hiv", "copd", "dvt", "nsaid", "nsaids",
    "paracetamol", "ibuprofen", "aspirin", "metformin", "insulin", "mg", "ml", "kg", "bpm",
    "covid", "migraine", "pneumonia", "asthma", "angina", "sinusitis", "gerd", "ulcer", "allergy",
})

# Simple deterministic ITRANS-style phonetic fallback for OOV Romanized Indic tokens
_CONSONANTS: list[tuple[str, str]] = [
    ("ksh", "क्ष"), ("gny", "ज्ञ"), ("chh", "छ"), ("kh", "ख"), ("gh", "घ"),
    ("ch", "च"), ("jh", "झ"), ("th", "थ"), ("dh", "ध"), ("ph", "फ"), ("bh", "भ"),
    ("sh", "श"), ("k", "क"), ("g", "ग"), ("c", "क"), ("j", "ज"), ("t", "त"), ("d", "द"),
    ("n", "न"), ("p", "प"), ("f", "फ"), ("b", "ब"), ("m", "म"), ("y", "य"), ("r", "र"),
    ("l", "ल"), ("v", "व"), ("w", "व"), ("s", "स"), ("h", "ह"), ("z", "झ"),
]
_VOWELS_INDEP: list[tuple[str, str]] = [
    ("aa", "आ"), ("ee", "ई"), ("oo", "ऊ"), ("ai", "ऐ"), ("au", "औ"),
    ("a", "अ"), ("i", "इ"), ("u", "उ"), ("e", "ए"), ("o", "ओ"),
]
_VOWELS_MATRA: list[tuple[str, str]] = [
    ("aa", "ा"), ("ee", "ी"), ("oo", "ू"), ("ai", "ै"), ("au", "ौ"),
    ("a", ""), ("i", "ि"), ("u", "ु"), ("e", "े"), ("o", "ो"),
]

_WORD_RE = re.compile(r"[A-Za-z]+|[\u0900-\u097F]+|\d+|[^\w\s]", re.UNICODE)


@dataclass(frozen=True)
class TransliterationCandidate:
    source: str
    candidates: tuple[str, ...]
    method: str  # curated_lexicon | aksharantar_index | phonetic_fallback | preserved_english | preserved_script
    ambiguous: bool
    confidence: float


@dataclass(frozen=True)
class TransliterationResult:
    original_text: str
    target_lang: str
    transliterated_text: str
    tokens: tuple[TransliterationCandidate, ...]
    ambiguous_tokens: tuple[str, ...]
    embedded_english_kept: tuple[str, ...]
    index_loaded: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_text": self.original_text,
            "target_lang": self.target_lang,
            "transliterated_text": self.transliterated_text,
            "ambiguous_tokens": list(self.ambiguous_tokens),
            "embedded_english_kept": list(self.embedded_english_kept),
            "index_loaded": self.index_loaded,
            "tokens": [
                {
                    "source": t.source,
                    "candidates": list(t.candidates),
                    "method": t.method,
                    "ambiguous": t.ambiguous,
                    "confidence": round(t.confidence, 3),
                }
                for t in self.tokens
            ],
        }


def _phonetic_roman_to_deva(word: str) -> str:
    s = word.lower()
    out: list[str] = []
    i = 0
    expect_matra = False
    while i < len(s):
        matched = False
        if not expect_matra:
            for pat, glyph in _VOWELS_INDEP:
                if s.startswith(pat, i):
                    out.append(glyph)
                    i += len(pat)
                    matched = True
                    expect_matra = False
                    break
            if matched:
                continue
        else:
            for pat, glyph in _VOWELS_MATRA:
                if s.startswith(pat, i):
                    out.append(glyph)
                    i += len(pat)
                    matched = True
                    expect_matra = False
                    break
            if matched:
                continue
        for pat, glyph in _CONSONANTS:
            if s.startswith(pat, i):
                if expect_matra:
                    out.append("्")
                out.append(glyph)
                i += len(pat)
                matched = True
                expect_matra = True
                break
        if not matched:
            out.append(s[i])
            i += 1
            expect_matra = False
    return "".join(out)


class LocalTransliterator:
    """Offline transliterator combining curated medical lexicon + Aksharantar index + phonetic fallback."""

    def __init__(self, index_dir: Path | None = None) -> None:
        self.index_dir = index_dir or INDEX_DIR
        self._ak_hi: dict[str, list[str]] = {}
        self._ak_mr: dict[str, list[str]] = {}
        self._loaded = False
        self._try_load_indexes()

    def _try_load_indexes(self) -> None:
        hi_p = self.index_dir / "aksharantar_hin_top.json"
        mr_p = self.index_dir / "aksharantar_mar_top.json"
        if hi_p.is_file():
            self._ak_hi = json.loads(hi_p.read_text(encoding="utf-8"))
        if mr_p.is_file():
            self._ak_mr = json.loads(mr_p.read_text(encoding="utf-8"))
        self._loaded = bool(self._ak_hi or self._ak_mr)

    def transliterate_word(self, word: str, target_lang: str = "hi") -> TransliterationCandidate:
        if not word.isascii() or not word.isalpha():
            return TransliterationCandidate(word, (word,), "preserved_script", False, 1.0)
        low = word.lower()
        cur = CURATED_ROMAN_TO_DEVA_MR if target_lang == "mr" else CURATED_ROMAN_TO_DEVA_HI
        ak = self._ak_mr if target_lang == "mr" else self._ak_hi
        if low in cur:
            cands = tuple(cur[low])
            return TransliterationCandidate(word, cands, "curated_lexicon", len(cands) > 1, 0.94 if len(cands) == 1 else 0.72)
        if low in _KEEP_ENGLISH_CLINICAL:
            return TransliterationCandidate(word, (word,), "preserved_english", False, 0.92)
        if low in ak:
            cands = tuple(ak[low][:3])
            return TransliterationCandidate(word, cands, "aksharantar_index", len(cands) > 1, 0.80 if len(cands) == 1 else 0.62)
        other_cur = CURATED_ROMAN_TO_DEVA_HI if target_lang == "mr" else CURATED_ROMAN_TO_DEVA_MR
        if low in other_cur:
            cands = tuple(other_cur[low])
            return TransliterationCandidate(word, cands, "curated_lexicon", True, 0.78)
        ph = _phonetic_roman_to_deva(word)
        return TransliterationCandidate(word, (ph, word), "phonetic_fallback", True, 0.45)

    def transliterate(self, text: str, target_lang: str = "hi") -> TransliterationResult:
        lang = "mr" if target_lang.lower().startswith("mr") else "hi"
        toks = _WORD_RE.findall(text or "")
        out_words: list[str] = []
        cand_list: list[TransliterationCandidate] = []
        amb: list[str] = []
        kept_en: list[str] = []
        for t in toks:
            c = self.transliterate_word(t, target_lang=lang)
            cand_list.append(c)
            out_words.append(c.candidates[0])
            if c.ambiguous:
                amb.append(t)
            if c.method == "preserved_english":
                kept_en.append(t)
        # Rejoin cleanly without spaces before punctuation
        joined = ""
        for w in out_words:
            if not joined or w in (".", ",", "?", "!", ";", ":", "।"):
                joined += w
            else:
                joined += " " + w
        return TransliterationResult(
            original_text=text or "",
            target_lang=lang,
            transliterated_text=joined,
            tokens=tuple(cand_list),
            ambiguous_tokens=tuple(dict.fromkeys(amb)),
            embedded_english_kept=tuple(dict.fromkeys(kept_en)),
            index_loaded=self._loaded,
        )
