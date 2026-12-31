"""Multilingual deterministic dialogue intent classifier (EN / HI / MR / Romanized / Mixed).

Covers all 15 consultation dialogue intents while strictly enforcing proposal-bound
confirmation semantics (an isolated "yes/हो/हाँ" must never confirm unrelated evidence!).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_INTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("CHANGE_LANGUAGE", re.compile(
        r"(?:\b(?:switch\s+to\s+(?:hindi|marathi|english)|change\s+language|hindi\s+mein|marathi\s+madhe|english\s+please)\b"
        r"|भाषा\s+बदल|हिंदी\s+में\s+बोल|मराठीत\s+बोला|मराठी\s+मध्ये|इंग्रजी)",
        re.IGNORECASE,
    )),
    ("OPEN_BODY_MAP", re.compile(
        r"(?:\b(?:open\s+body\s*map|show\s+body\s*map|body\s*map|anatomy\s+map)\b"
        r"|बॉडी\s*मैप|शरीर\s*मानचित्र|शरीराचा\s*नकाशा|अंग\s*दिखा)",
        re.IGNORECASE,
    )),
    ("SHOW_NOTES", re.compile(
        r"(?:\b(?:show\s+notes|my\s+notes|confirmed\s+observations)\b"
        r"|मेरे\s+नोट्स|माझ्या\s+नोंदी|नोंदी\s+दाखवा|नोट्स\s+दिखाओ)",
        re.IGNORECASE,
    )),
    ("REQUEST_SUMMARY", re.compile(
        r"(?:\b(?:summary|finish\s+assessment|show\s+report|results?)\b"
        r"|सारांश|रिपोर्ट\s+दिखा|निष्कर्ष|सारांश\s+दाखवा)",
        re.IGNORECASE,
    )),
    ("REPEAT_QUESTION", re.compile(
        r"(?:\b(?:repeat|say\s+again|pardon|dobara|punha\s+sanga|phir\s+se)\b"
        r"|दोबारा\s+पूछ|फिर\s+से\s+बोल|पुन्हा\s+सांगा|परत\s+विचारा)",
        re.IGNORECASE,
    )),
    ("EXPLAIN_QUESTION", re.compile(
        r"(?:\b(?:explain|what\s+does\s+that\s+mean|why\s+are\s+you\s+asking|matlab\s+kya|artha\s+kay)\b"
        r"|इसका\s+मतलब|समझाइए|क्यों\s+पूछ\s+रहे|याचा\s+अर्थ|का\s+विचारताय|स्पष्ट\s+करा)",
        re.IGNORECASE,
    )),
    ("CORRECT_OBSERVATION", re.compile(
        r"(?:\b(?:correct|change\s+that|actually\s+no|actually\s+yes|galat\s+hai|chukicha\s+ahe)\b"
        r"|गलत\s+है|बदल\s+दो|सुधारो|चुकीचं\s+आहे|बदला|दुरुस्त\s+करा)",
        re.IGNORECASE,
    )),
    ("REJECT_OBSERVATION", re.compile(
        r"(?:\b(?:reject\s+all|reject|discard|cancel\s+proposal|hata\s+do|nakara)\b"
        r"|अस्वीकार|हटा\s+दो|रद्द\s+करो|नाकारा|काढून\s+टाका)",
        re.IGNORECASE,
    )),
    ("CONFIRM_OBSERVATION", re.compile(
        r"(?:\b(?:confirm\s+all|confirm|accept|sahi\s+hai|barobar\s+ahe)\b"
        r"|पुष्टि\s+करें|सही\s+है|हाँ\s+सही|बरोबर\s+आहे|खात्री\s+करा|मान्य\s+आहे)",
        re.IGNORECASE,
    )),
    ("PAUSE", re.compile(
        r"(?:\b(?:pause|hold\s+on|wait\s+a\s+moment|ruko|roko|thamba)\b"
        r"|रुकिए|रुको|रोकें|थांबा|थोडा\s+वेळ)",
        re.IGNORECASE,
    )),
    ("RESUME", re.compile(
        r"(?:\b(?:resume|continue|start\s+again|chalu\s+karo|suru\s+kara)\b"
        r"|जारी\s+रखें|फिर\s+शुरू|पुन्हा\s+सुरू|सुरू\s+करा)",
        re.IGNORECASE,
    )),
    ("STOP", re.compile(
        r"(?:\b(?:stop|end\s+session|quit|band\s+karo|band\s+kara)\b"
        r"|बंद\s+करो|सत्र\s+समाप्त|थांबवा|बंद\s+करा)",
        re.IGNORECASE,
    )),
    ("UNKNOWN", re.compile(
        r"^\s*(?:unknown|not\s+sure|don't\s+know|no\s+idea|maybe|perhaps|skip|"
        r"पता\s+नहीं|पता\s+नही|मालूम\s+नहीं|शायद|याद\s+नहीं|"
        r"माहीत\s+नाही|माहित\s+नाही|कदाचित|आठवत\s+नाही|नक्की\s+माहीत\s+नाही|"
        r"pata\s+nahi|mahit\s+nahi|shayad|kadachit)\s*[.!।?]*\s*$",
        re.IGNORECASE,
    )),
    ("YES", re.compile(
        r"^\s*(?:yes|yeah|yep|yup|haan|han|ji|ho|hoy|correct)\s*[.!।]*\s*$|^\s*(?:हाँ|हां|जी\s+हाँ|जी|हो|होय)\s*[.!।]*\s*$",
        re.IGNORECASE,
    )),
    ("NO", re.compile(
        r"^\s*(?:no|nope|nah|nahi|nahin|naahi|na)\s*[.!।]*\s*$|^\s*(?:नहीं|नही|नाही|नाहीये|ना)\s*[.!।]*\s*$",
        re.IGNORECASE,
    )),
)


@dataclass(frozen=True)
class MultilingualIntentResult:
    intent: str
    confidence: float
    is_isolated_affirmative: bool
    requires_bound_proposal: bool


def classify_multilingual_intent(text: str) -> MultilingualIntentResult:
    t = (text or "").strip()
    if not t:
        return MultilingualIntentResult("UNKNOWN", 0.0, False, False)
    for name, pat in _INTENT_PATTERNS:
        if pat.search(t):
            isolated_yes = name == "YES"
            return MultilingualIntentResult(
                intent=name,
                confidence=0.95 if name in ("STOP", "PAUSE", "RESUME", "YES", "NO", "UNKNOWN") else 0.88,
                is_isolated_affirmative=isolated_yes,
                requires_bound_proposal=name in ("YES", "CONFIRM_OBSERVATION", "REJECT_OBSERVATION", "CORRECT_OBSERVATION"),
            )
    return MultilingualIntentResult("SYMPTOM_OR_FREE_TEXT", 0.65, False, False)
