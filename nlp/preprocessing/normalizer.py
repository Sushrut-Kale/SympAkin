"""Stage 8: Offset-Preserving Clinical Text Normalization, Tokenization & Sentence Segmentation."""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass

from nlp.core.exceptions import InvalidInputTextError

# Safe non-destructive informal patient slang & contraction expansions (preserving negations intact!)
INFORMAL_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bhv\b", re.IGNORECASE), "have"),
    (re.compile(r"\bw/\b", re.IGNORECASE), "with"),
    (re.compile(r"\bw/o\b", re.IGNORECASE), "without"),
    (re.compile(r"\bdont\b", re.IGNORECASE), "don't"),
    (re.compile(r"\bdidnt\b", re.IGNORECASE), "didn't"),
    (re.compile(r"\bcant\b", re.IGNORECASE), "can't"),
    (re.compile(r"\bwont\b", re.IGNORECASE), "won't"),
    (re.compile(r"\bim\b", re.IGNORECASE), "i'm"),
    (re.compile(r"\bsymps\b", re.IGNORECASE), "symptoms"),
    (re.compile(r"\btemp\b", re.IGNORECASE), "temperature"),
    (re.compile(r"\bbp\b"), "blood pressure"),
    (re.compile(r"\bsob\b", re.IGNORECASE), "shortness of breath"),
)

REPEAT_CHAR_RE = re.compile(r"([a-zA-Z])\1{2,}")
HTML_TAG_RE = re.compile(r"<[^>]+>")
TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’.-][A-Za-z0-9]+)*°?|°[CF]|[^\s]")
SENT_SPLIT_RE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")


@dataclass(frozen=True)
class NormalizedText:
    original_text: str
    normalized_text: str
    # norm_to_orig_start[i] and norm_to_orig_end[i] map every char index i in normalized_text back to original_text!
    norm_to_orig_start: tuple[int, ...]
    norm_to_orig_end: tuple[int, ...]
    control_chars_stripped: int = 0
    truncated: bool = False

    def map_span_to_original(self, norm_start: int, norm_end: int) -> tuple[int, int]:
        if not self.normalized_text or norm_start >= norm_end:
            return (0, 0)
        ns = max(0, min(norm_start, len(self.norm_to_orig_start) - 1))
        ne = max(ns + 1, min(norm_end, len(self.norm_to_orig_end)))
        orig_s = self.norm_to_orig_start[ns]
        orig_e = self.norm_to_orig_end[ne - 1]
        if orig_e < orig_s:
            orig_e = orig_s
        return (orig_s, orig_e)


@dataclass(frozen=True)
class TextSpan:
    text: str
    start: int
    end: int
    orig_start: int
    orig_end: int


def _apply_edit_tracked_sub(
    chars: list[str],
    starts: list[int],
    ends: list[int],
    pattern: re.Pattern[str],
    repl_fn,
) -> tuple[list[str], list[int], list[int]]:
    txt = "".join(chars)
    matches = list(pattern.finditer(txt))
    if not matches:
        return chars, starts, ends
    new_c: list[str] = []
    new_s: list[int] = []
    new_e: list[int] = []
    cursor = 0
    for m in matches:
        ms, me = m.start(), m.end()
        if ms > cursor:
            new_c.extend(chars[cursor:ms])
            new_s.extend(starts[cursor:ms])
            new_e.extend(ends[cursor:ms])
        rep = repl_fn(m)
        os_span = starts[ms]
        oe_span = ends[me - 1]
        for ch in rep:
            new_c.append(ch)
            new_s.append(os_span)
            new_e.append(oe_span)
        cursor = me
    if cursor < len(chars):
        new_c.extend(chars[cursor:])
        new_s.extend(starts[cursor:])
        new_e.extend(ends[cursor:])
    return new_c, new_s, new_e


def normalize_clinical_input(raw_text: str, max_chars: int = 8192) -> NormalizedText:
    """Normalize text while tracking exact character offsets back to original raw_text."""
    if not isinstance(raw_text, str):
        raise InvalidInputTextError("Input text must be a string.")
    if not raw_text.strip():
        raise InvalidInputTextError("Input text cannot be empty.")

    truncated = len(raw_text) > max_chars
    orig = raw_text[:max_chars] if truncated else raw_text

    chars: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    ctrl_stripped = 0

    i = 0
    n = len(orig)
    prev_space = False
    while i < n:
        ch = orig[i]
        # Strip unexpected control chars except \n and \t
        if ord(ch) < 32 and ch not in ("\n", "\t"):
            ctrl_stripped += 1
            i += 1
            continue
        # Strip inline HTML tags cleanly while tracking original span
        if ch == "<":
            m_tag = HTML_TAG_RE.match(orig, i)
            if m_tag:
                if not prev_space and chars:
                    chars.append(" ")
                    starts.append(i)
                    ends.append(m_tag.end())
                    prev_space = True
                i = m_tag.end()
                continue
        norm_ch = unicodedata.normalize("NFC", ch)
        if norm_ch in ("\u2018", "\u2019"):
            norm_ch = "'"
        elif norm_ch in ("\u201c", "\u201d"):
            norm_ch = '"'

        if norm_ch.isspace():
            if not prev_space and chars:
                chars.append(" ")
                starts.append(i)
                ends.append(i + 1)
                prev_space = True
            i += 1
            continue
        prev_space = False
        for c_sub in norm_ch:
            chars.append(c_sub)
            starts.append(i)
            ends.append(i + 1)
        i += 1

    while chars and chars[-1] == " ":
        chars.pop()
        starts.pop()
        ends.pop()

    # Collapse 3+ repeated alpha letters safely ("headaaache" -> "headaache") preserving double letters ("chills")
    chars, starts, ends = _apply_edit_tracked_sub(
        chars, starts, ends, REPEAT_CHAR_RE, lambda m: m.group(1) * 2
    )

    # Apply safe informal expansions / unambiguous clinical acronyms with tracked offsets
    for pat, rep in INFORMAL_REPLACEMENTS:
        chars, starts, ends = _apply_edit_tracked_sub(chars, starts, ends, pat, lambda _m, r=rep: r)

    # Decode HTML entities like &amp; carefully if any remain
    chars, starts, ends = _apply_edit_tracked_sub(
        chars, starts, ends, re.compile(r"&(?:amp|lt|gt|quot|nbsp);"), lambda m: html.unescape(m.group(0))
    )

    return NormalizedText(
        original_text=orig,
        normalized_text="".join(chars),
        norm_to_orig_start=tuple(starts),
        norm_to_orig_end=tuple(ends),
        control_chars_stripped=ctrl_stripped,
        truncated=truncated,
    )


def segment_sentences(norm: NormalizedText) -> list[TextSpan]:
    spans: list[TextSpan] = []
    txt = norm.normalized_text
    for m in SENT_SPLIT_RE.finditer(txt):
        seg = m.group(0).strip()
        if not seg:
            continue
        s = txt.find(seg, m.start(), m.end())
        e = s + len(seg)
        os, oe = norm.map_span_to_original(s, e)
        spans.append(TextSpan(text=seg, start=s, end=e, orig_start=os, orig_end=oe))
    return spans


def tokenize_text(norm: NormalizedText, max_tokens: int = 1500) -> list[TextSpan]:
    toks: list[TextSpan] = []
    for m in TOKEN_RE.finditer(norm.normalized_text):
        os, oe = norm.map_span_to_original(m.start(), m.end())
        toks.append(TextSpan(text=m.group(0), start=m.start(), end=m.end(), orig_start=os, orig_end=oe))
        if len(toks) >= max_tokens:
            break
    return toks
