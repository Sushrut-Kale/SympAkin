"""Language-aware clinical context extraction (negation, uncertainty, temporality, experiencer, laterality).

Preserves strict clause boundaries across contrastive conjunctions (but/lekin/लेकिन/पण/मगर/पर)
and NEVER converts UNKNOWN/UNCERTAIN into ABSENT or family/historical/hypothetical mentions
into current patient symptoms.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# Contrastive clause delimiters (strict negation-scope barriers!)
# Excludes Hindi postposition "पर" ("on") and Marathi verb "yet" ("येत") unless used as true contrastive conjunctions.
CLAUSE_SPLIT_RE = re.compile(
    r"[,;!?।\.]+|\s+(?:but|however|although|except|लेकिन|मगर|परंतु|किंतु|पण|तरीही|lekin|magar|pan|parantu)\s+",
    re.IGNORECASE,
)
_HI_CLAUSE_END_BEFORE_PAR = re.compile(
    r"(?:^|[\s\u0900-\u097Fw])(?:है|हैं|था|थी|थे|हूँ|हूं|नहीं|नही|गया|गई|गए|हुआ|हुई|आया|आती|आता|रहा|रही|रहे|लगा|लगी|सकता|सकती|hai|hain|tha|thi|nahi|nahin|gaya|hua|raha|rahi)$",
    re.IGNORECASE,
)
_MR_VERB_BEFORE_YET = re.compile(
    r"(?:gheta|karata|karta|bolta|bolata|chalta|chalata|samjat|sangat|sangta|disat|aathvat|bhagta|vaas|vas|shwas|swas|dhaap|dhap|chakkar|ulti|taap|sardi|khokla|dam)$",
    re.IGNORECASE,
)
_MR_AUX_AFTER_YET = re.compile(
    r"^(?:nahi|naahi|nahiye|nahin|ahe|aahe|hota|hoti|asel|nasel|hotey|hotoy|hotay)\b",
    re.IGNORECASE,
)
_CAND_PAR_YET_RE = re.compile(r"\s+(पर|par|yet)\s+", re.IGNORECASE)

# Negation markers (Hindi, Marathi, Romanized, English) — checked ONLY within the same clause!
_NEG_AFTER_RE = re.compile(
    r"(?<![\u0900-\u097F\w])(?:नहीं|नही|नाहीये|नाहीत|नाही|नव्हता|नव्हती|नव्हते|nahin|naahi|nahiye|nahi)(?![\u0900-\u097F\w])",
    re.IGNORECASE,
)
_NEG_BEFORE_RE = re.compile(
    r"(?:\b(?:no|not|without|denies|denied|never|negative\s+for|don't\s+have|do\s+not\s+have|don't|haven't|doesn't)\b"
    r"|(?<![\u0900-\u097F\w])(?:बिना|बगैर|शिवाय|bina|shivaay)(?![\u0900-\u097F\w]))",
    re.IGNORECASE,
)

# Explicit UNKNOWN (distinct from ABSENT and UNCERTAIN!)
_UNKNOWN_RE = re.compile(
    r"(?:\b(?:don't\s+know|do\s+not\s+know|unknown|can't\s+remember|cannot\s+remember|don't\s+remember|no\s+idea|unsure\s+if)\b"
    r"|(?<![\u0900-\u097F\w])(?:पता\s+नहीं|पता\s+नही|मालूम\s+नहीं|ठीक\s+से\s+याद\s+नहीं|याद\s+नहीं|"
    r"माहीत\s+नाही|माहित\s+नाही|नक्की\s+सांगता\s+येत\s+नाही|आठवत\s+नाही|pata\s+nahi|maloom\s+nahi|"
    r"yaad\s+nahi|mahit\s+nahi|aathvat\s+nahi|nakki\s+sangta\s+yet\s+nahi)(?![\u0900-\u097F\w]))",
    re.IGNORECASE,
)

# Explicit UNCERTAIN / hedged
_UNCERTAIN_RE = re.compile(
    r"(?:\b(?:maybe|perhaps|possibly|might|not\s+sure|uncertain|probably|seems?\s+like)\b"
    r"|(?<![\u0900-\u097F\w])(?:शायद|हो\s+सकता\s+है|हो\s+सकती\s+है|लगता\s+है|पक्का\s+नहीं|"
    r"कदाचित|असू\s+शकतं|असू\s+शकते|नक्की\s+नाही|वाटतंय\s+पण|"
    r"shayad|ho\s+sakta|pakka\s+nahi|kadachit|nakki\s+nahi)(?![\u0900-\u097F\w]))",
    re.IGNORECASE,
)

# Hypothetical / future
_HYPOTHETICAL_RE = re.compile(
    r"(?:\b(?:what\s+if|if\s+i|in\s+case|might\s+get|worried\s+about\s+getting)\b"
    r"|(?<![\u0900-\u097F\w])(?:अगर\s+.{0,32}(?:हुआ|हुई|हो\s+तो|तो)|यदि|जर\s+.{0,32}(?:झाला|झाली|तर)|agar|jar)(?![\u0900-\u097F\w]))",
    re.IGNORECASE,
)

# Historical / resolved
_HISTORICAL_RE = re.compile(
    r"(?:\b(?:last\s+year|last\s+month|years?\s+ago|months?\s+ago|previously|in\s+the\s+past|used\s+to\s+have|history\s+of|resolved|recovered|went\s+away)\b"
    r"|(?<![\u0900-\u097F\w])(?:पिछले\s+साल|पिछले\s+महीने|पहले\s+हुआ\s+था|ठीक\s+हो\s+गया|खत्म\s+हो\s+गया|था|थी|"
    r"गेल्या\s+वर्षी|गेल्या\s+महिन्यात|महिन्यांपूर्वी|आला\s+होता|आली\s+होती|झाला\s+होता|होता|होती|बरा\s+झाला|बरी\s+झाली|"
    r"pichle\s+saal|pichle\s+mahine|gelya\s+varshi|gelya\s+mahinyat|aala\s+hota|tha\s+ab\s+nahi)(?![\u0900-\u097F\w]))",
    re.IGNORECASE,
)

# Family member / other-person experiencer
_FAMILY_RE = re.compile(
    r"(?:\b(?:my\s+father|my\s+mother|father|mother|dad|mom|brother|sister|grandfather|grandmother|family\s+member|family\s+history|son|daughter|husband|wife)\b"
    r"|(?<![\u0900-\u097F\w])(?:पिताजी|माताजी|पापा|मम्मी|माँ|मां|दादाजी|दादीजी|भाई\s+को|बहन\s+को|परिवार\s+में|"
    r"आईला|वडिलांना|बाबांना|आजोबांना|आजीला|भावाला|बहिणीला|मुलाला|मुलीला|नवऱ्याला|बायकोला|घरात|"
    r"pitaji|mataji|aaila|vadilanna|babanna|bhai\s+ko|behen\s+ko)(?![\u0900-\u097F\w]))",
    re.IGNORECASE,
)

# Patient-perspective laterality patterns
_LATERALITY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("BILATERAL", re.compile(r"(?:\b(?:both|bilateral|dono|donhi)\b|दोनों|दोन्ही)", re.IGNORECASE)),
    ("LEFT", re.compile(r"(?:\b(?:left|bayan|baaya|baye|baayen|bayen|dava|daava|davya)\b|बायां|बायें|बाया|बाएं|डावा|डाव्या|डावी|डावे)", re.IGNORECASE)),
    ("RIGHT", re.compile(r"(?:\b(?:right|dayan|daaya|daye|daayen|dayen|ujva|ujava|ujvya)\b|दायां|दायें|दाया|दाएं|उजवा|उजव्या|उजवी|उजवे)", re.IGNORECASE)),
    ("CENTRAL", re.compile(r"(?:\b(?:center|central|middle|midline|beech|madhye)\b|बीच\s+में|मध्यभागी)", re.IGNORECASE)),
    ("UPPER", re.compile(r"(?:\b(?:upper|top|upar|var|varchi)\b|ऊपर|ऊपरी|वरचा|वरच्या|वर)", re.IGNORECASE)),
    ("LOWER", re.compile(r"(?:\b(?:lower|bottom|neeche|niche|khal|khalchi)\b|नीचे|निचले|खालचा|खालच्या|खाली)", re.IGNORECASE)),
    ("POSTERIOR", re.compile(r"(?:\b(?:back|behind|posterior|peeche|piche|maage|mage)\b|पीछे|मागच्या|मागे)", re.IGNORECASE)),
    ("ANTERIOR", re.compile(r"(?:\b(?:front|anterior|aage|pudhe)\b|आगे|पुढच्या|पुढे)", re.IGNORECASE)),
)


@dataclass(frozen=True)
class ClauseContext:
    text: str
    start: int
    end: int
    presence_status: str  # PRESENT | ABSENT | UNCERTAIN | UNKNOWN
    temporality: str      # CURRENT | HISTORICAL | HYPOTHETICAL
    experiencer: str      # PATIENT | FAMILY
    laterality: str | None
    negation_triggered: bool
    unknown_triggered: bool
    uncertain_triggered: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "start": self.start,
            "end": self.end,
            "presence_status": self.presence_status,
            "temporality": self.temporality,
            "experiencer": self.experiencer,
            "laterality": self.laterality,
            "negation_triggered": self.negation_triggered,
            "unknown_triggered": self.unknown_triggered,
            "uncertain_triggered": self.uncertain_triggered,
        }


def split_clauses_with_spans(text: str) -> list[tuple[str, int, int]]:
    """Split text into clauses strictly at punctuation and genuine contrastive conjunctions, keeping offsets.

    V8.0 fix:
    - Does NOT split on Hindi postposition "पर" ("on", e.g. "त्वचा पर चकत्ते") or Romanized "par".
    - Does NOT split on Marathi verb "yet" ("येत", e.g. "shwas gheta yet nahi").
    """
    base_spans: list[tuple[str, int, int]] = []
    pos = 0
    for m in CLAUSE_SPLIT_RE.finditer(text):
        seg = text[pos:m.start()].strip()
        if seg:
            lead = len(text[pos:m.start()]) - len(text[pos:m.start()].lstrip())
            s = pos + lead
            base_spans.append((seg, s, s + len(seg)))
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        lead = len(text[pos:]) - len(text[pos:].lstrip())
        s = pos + lead
        base_spans.append((tail, s, s + len(tail)))
    if not base_spans:
        return [(text.strip(), 0, len(text.strip()))] if text.strip() else []

    # Second pass: only split on "पर"/"par" after a finite clause ending, and "yet" only when NOT Marathi verb "येत"
    final_spans: list[tuple[str, int, int]] = []
    for seg, base_s, _ in base_spans:
        cur = 0
        for m in _CAND_PAR_YET_RE.finditer(seg):
            tok = m.group(1).lower()
            left = seg[cur : m.start()].rstrip()
            right = seg[m.end() :].lstrip()
            should_split = False
            if tok in ("पर", "par"):
                if _HI_CLAUSE_END_BEFORE_PAR.search(left):
                    should_split = True
            elif tok == "yet":
                is_mr_verb = bool(_MR_VERB_BEFORE_YET.search(left) or _MR_AUX_AFTER_YET.search(right))
                if not is_mr_verb and left and right:
                    should_split = True
            if should_split and left:
                lead = len(seg[cur : m.start()]) - len(seg[cur : m.start()].lstrip())
                s = base_s + cur + lead
                final_spans.append((left, s, s + len(left)))
                cur = m.end()
        rem = seg[cur:].strip()
        if rem:
            lead = len(seg[cur:]) - len(seg[cur:].lstrip())
            s = base_s + cur + lead
            final_spans.append((rem, s, s + len(rem)))
    return final_spans


def detect_laterality(text: str) -> str | None:
    """Detect patient-perspective laterality/region modifier in a clause."""
    for label, pat in _LATERALITY_PATTERNS:
        if pat.search(text):
            return label
    return None


def analyze_clause_context(clause: str, start: int = 0, end: int | None = None) -> ClauseContext:
    """Analyze negation, unknown, uncertainty, temporality, experiencer, and laterality inside ONE clause."""
    en = start + len(clause) if end is None else end
    is_unknown = bool(_UNKNOWN_RE.search(clause))
    is_uncertain = bool(_UNCERTAIN_RE.search(clause)) and not is_unknown
    is_neg = bool(_NEG_AFTER_RE.search(clause) or _NEG_BEFORE_RE.search(clause))
    is_hypo = bool(_HYPOTHETICAL_RE.search(clause))
    is_fam = bool(_FAMILY_RE.search(clause))
    is_hist = bool(_HISTORICAL_RE.search(clause))

    # Critical safety semantics: UNKNOWN ALWAYS wins over ABSENT (e.g., "पता नहीं" contains "नहीं"!)
    if is_unknown:
        status = "UNKNOWN"
        is_neg = False
    elif is_uncertain:
        status = "UNCERTAIN"
    elif is_neg:
        status = "ABSENT"
    else:
        status = "PRESENT"

    temporality = "HYPOTHETICAL" if is_hypo else ("HISTORICAL" if is_hist else "CURRENT")
    experiencer = "FAMILY" if is_fam else "PATIENT"
    laterality = detect_laterality(clause)

    return ClauseContext(
        text=clause,
        start=start,
        end=en,
        presence_status=status,
        temporality=temporality,
        experiencer=experiencer,
        laterality=laterality,
        negation_triggered=is_neg,
        unknown_triggered=is_unknown,
        uncertain_triggered=is_uncertain,
    )


def analyze_utterance_clauses(text: str) -> list[ClauseContext]:
    return [analyze_clause_context(seg, s, e) for seg, s, e in split_clauses_with_spans(text)]
