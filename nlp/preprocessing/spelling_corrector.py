"""Stage 11: Conservative Medical Spelling Correction via RapidFuzz."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from rapidfuzz import fuzz, process

PROTECTED_WORDS: frozenset[str] = frozenset({
    "pain", "ache", "fever", "cough", "chills", "rash", "cold", "mild", "none",
    "have", "has", "had", "with", "without", "never", "denies", "deny", "left", "right",
    "upper", "lower", "days", "week", "weeks", "month", "months", "year", "years",
    "severe", "dizzy", "nausea", "vomit", "sweat", "swollen", "tight", "chest", "head",
    "throat", "stomach", "belly", "heart", "breath", "breathing", "blood", "pressure",
    "father", "mother", "sister", "brother", "maybe", "might", "unsure", "actually",
    "should", "would", "could", "about", "after", "before", "where", "which", "there",
    "their", "these", "those", "other", "being", "having", "think", "doing", "thing",
    "develop", "really", "rather", "answer", "normally", "everything", "whether",
})

# High-value lay misspelling anchors (transpositions & phonetic drops) supplemented dynamically by lexicon single words
CORE_SPELL_VOCAB: tuple[str, ...] = (
    "headache", "nausea", "vomiting", "dizziness", "diarrhea", "fatigue",
    "shortness", "breathing", "coughing", "wheezing", "palpitations", "rash",
    "itching", "swelling", "chills", "fever", "soreness", "migraine", "vertigo",
    "constipation", "heartburn", "insomnia", "weakness", "numbness", "tingling",
    "seizure", "fainting", "bleeding", "congestion", "temperature", "stomachache",
)


@dataclass(frozen=True)
class SpellingCandidate:
    original_token: str
    corrected_token: str
    similarity_score: float
    is_ambiguous: bool
    competing_candidates: tuple[str, ...]


class ConservativeMedicalSpellChecker:
    """Safely suggests or applies spelling fixes ONLY on clear clinical typos (never medications/abbreviations/numbers)."""

    def __init__(
        self,
        vocabulary: Iterable[str] = (),
        min_word_len: int = 5,
        score_threshold: float = 82.0,
        ambiguity_margin: float = 3.0,
        protected_medications: Iterable[str] = (),
    ) -> None:
        vocab_set = set(CORE_SPELL_VOCAB)
        for w in vocabulary:
            wl = w.strip().lower()
            if wl.isalpha() and len(wl) >= min_word_len:
                vocab_set.add(wl)
        self.vocab: list[str] = sorted(vocab_set)
        self.vocab_set: frozenset[str] = frozenset(self.vocab)
        self.med_set: frozenset[str] = frozenset(m.strip().lower() for m in protected_medications if m)
        self.min_word_len = min_word_len
        self.score_threshold = score_threshold
        self.ambiguity_margin = ambiguity_margin

    def check_token(self, token: str, known_lexicon_words: set[str] | frozenset[str] = frozenset()) -> SpellingCandidate | None:
        # Never touch uppercase abbreviations, digits, symbols, medications, or known valid words
        if not token.isalpha() or token.isupper() or len(token) < self.min_word_len:
            return None
        tl = token.lower()
        if tl in PROTECTED_WORDS or tl in self.vocab_set or tl in self.med_set or tl in known_lexicon_words:
            return None

        # Only consider candidates sharing starting character or within tight edit bounds
        pref_pool = [w for w in self.vocab if w[0] == tl[0] and abs(len(w) - len(tl)) <= 2]
        if not pref_pool:
            pref_pool = [w for w in self.vocab if abs(len(w) - len(tl)) <= 2]
        if not pref_pool:
            return None

        matches = process.extract(tl, pref_pool, scorer=fuzz.ratio, limit=3)
        if not matches or matches[0][1] < self.score_threshold:
            return None

        best_w, best_sc, _ = matches[0]
        # Suppress risky high-ambiguity replacements across close competing concepts (e.g. two distinct clinical words within 3.0 pts)
        close = [m[0] for m in matches if (best_sc - m[1]) <= self.ambiguity_margin]
        is_ambig = len(close) > 1
        return SpellingCandidate(
            original_token=token,
            corrected_token=best_w,
            similarity_score=round(float(best_sc), 2),
            is_ambiguous=is_ambig,
            competing_candidates=tuple(close),
        )
