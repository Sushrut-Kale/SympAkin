"""Stage 12 & 13: Lexical Entity Linking (BM25/Char-NGram/Fuzzy) & Ambiguity Clarification Resolver."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from rapidfuzz import fuzz

from nlp.core.schemas import CandidateConcept, ClarificationRequest
from nlp.entity_recognition.ner_engine import RawEntitySpan
from nlp.entity_recognition.trie_matcher import ConceptRecord, LocalTerminologyIndex

# Distinct clinical confusion pairs documented in Section 12 — NEVER auto-merge!
HARD_NEGATIVE_CLUSTERS: tuple[tuple[set[str], str, str], ...] = (
    ({"dizziness", "dizzy", "lightheadedness"}, "vertigo", "Clarify sensation: spinning room (vertigo) vs lightheadedness/unsteadiness (dizziness)?"),
    ({"chest pain"}, "chest tightness", "Clarify chest sensation: sharp/aching pain vs pressure/tightness?"),
    ({"fatigue", "tiredness"}, "muscle weakness", "Clarify symptom: generalized tiredness vs focal limb muscle weakness?"),
    ({"nausea"}, "vomiting", "Clarify symptom: feeling sick (nausea) vs physically vomiting?"),
    ({"nasal congestion", "blocked nose"}, "shortness of breath", "Clarify breathing: blocked nose vs lung shortness of breath?"),
)

HIGH_AMBIGUITY_TERMS: dict[str, tuple[str, list[dict[str, str]]]] = {
    "pressure": (
        "AMBIGUOUS_SENSATION_PRESSURE",
        [
            {"label": "Chest pressure / tightness", "evidence_id": "E_55"},
            {"label": "Blood pressure reading", "evidence_id": "CLINICAL_MEASUREMENT"},
            {"label": "Headache / sinus pressure", "evidence_id": "E_53"},
        ],
    ),
    "dizzy": (
        "AMBIGUOUS_DIZZY_VS_VERTIGO",
        [
            {"label": "Lightheadedness / dizziness", "canonical_id": "HP:0002321"},
            {"label": "Room spinning (vertigo)", "canonical_id": "HP:0002321_VERTIGO"},
        ],
    ),
    "stomach pain": (
        "ANATOMICAL_LOCALIZATION_NEEDED",
        [
            {"label": "Epigastric / upper abdomen", "evidence_id": "E_55@V_180"},
            {"label": "Lower abdomen / suprapubic", "evidence_id": "E_55@V_152"},
            {"label": "Generalized abdominal pain", "evidence_id": "E_53"},
        ],
    ),
    "ms": (
        "AMBIGUOUS_ABBREVIATION_MS",
        [
            {"label": "Multiple sclerosis", "canonical_id": "MONDO:0005301"},
            {"label": "Mitral stenosis", "canonical_id": "MONDO:0002016"},
            {"label": "Morphine sulfate", "canonical_id": "RXNORM:7052"},
        ],
    ),
}


def bm25_token_overlap_score(query: str, target: str) -> float:
    q_toks = re.findall(r"[a-z0-9]+", query.lower())
    t_toks = re.findall(r"[a-z0-9]+", target.lower())
    if not q_toks or not t_toks:
        return 0.0
    t_cnt = Counter(t_toks)
    k1 = 1.2
    score = 0.0
    for q in set(q_toks):
        tf = t_cnt.get(q, 0)
        if tf > 0:
            score += (tf * (k1 + 1.0)) / (tf + k1)
    max_possible = len(set(q_toks)) * (1.0 + 1.0)
    return min(1.0, score / max(1e-9, max_possible))


def lexical_combined_score(query: str, alias: str, pref: str) -> float:
    bm = max(bm25_token_overlap_score(query, alias), bm25_token_overlap_score(query, pref))
    fz = max(fuzz.token_sort_ratio(query.lower(), alias.lower()), fuzz.token_sort_ratio(query.lower(), pref.lower())) / 100.0
    exact = 1.0 if query.lower().strip() in (alias.lower().strip(), pref.lower().strip()) else 0.0
    return round(max(exact, 0.60 * fz + 0.40 * bm), 4)


def link_and_check_ambiguity(
    span: RawEntitySpan,
    raw_full_text: str,
    index: LocalTerminologyIndex,
) -> tuple[list[CandidateConcept], ClarificationRequest | None, str | None]:
    """Rank lexical candidates for span and emit CLARIFICATION_REQUIRED when genuinely ambiguous."""
    q_low = span.norm_text.lower().strip()
    candidates: list[CandidateConcept] = []
    seen_ids: set[str] = set()

    for rec in span.candidates:
        if rec.canonical_id in seen_ids:
            continue
        seen_ids.add(rec.canonical_id)
        sc = lexical_combined_score(q_low, rec.alias, rec.preferred_term)
        candidates.append(CandidateConcept(
            canonical_id=rec.canonical_id,
            preferred_term=rec.preferred_term,
            matched_alias=rec.alias,
            entity_type=rec.entity_type,
            source=rec.source_dataset,
            matching_method=span.extraction_method,
            lexical_score=sc,
            ambiguity_status="UNAMBIGUOUS",
            license_tier=rec.license_tier,
        ))

    candidates.sort(
        key=lambda c: (
            -c.lexical_score,
            0 if c.source == "curated_core" else (1 if c.license_tier == "unrestricted" else 2),
            c.canonical_id,
        )
    )

    # 1. Explicit ambiguity rules (polysemous abbreviations, "pressure", "stomach pain", etc.)
    clar: ClarificationRequest | None = None
    amb_reason: str | None = None

    if q_low in HIGH_AMBIGUITY_TERMS:
        amb_reason, opts = HIGH_AMBIGUITY_TERMS[q_low]
        # Avoid clarification if the patient already stated clarity in surrounding text (e.g. "everything is spinning")
        if q_low == "dizzy" and "spinning" in raw_full_text.lower():
            pass
        else:
            clar = ClarificationRequest(
                clarification_id=f"clar_{span.orig_start}_{span.orig_end}",
                trigger_text=span.orig_text,
                reason=amb_reason,
                prompt=f"Could you clarify what you mean by '{span.orig_text}'?",
                options=opts,
            )

    # 2. Check chest pain vs chest tightness confusion ("tight, but I don't know if it is pain")
    if ("chest" in raw_full_text.lower() and "tight" in raw_full_text.lower() and "pain" in raw_full_text.lower() and "not sure" in raw_full_text.lower() or "don't know" in raw_full_text.lower()) and q_low in ("chest tightness", "chest feels tight", "chest pain"):
        amb_reason = "AMBIGUOUS_CHEST_PAIN_VS_TIGHTNESS"
        clar = ClarificationRequest(
            clarification_id=f"clar_chest_{span.orig_start}",
            trigger_text=span.orig_text,
            reason=amb_reason,
            prompt="Are you feeling sharp/aching pain in your chest, or tightness/pressure?",
            options=[
                {"label": "Chest pain", "canonical_id": "HP:0100749", "evidence_id": "E_53"},
                {"label": "Chest tightness / pressure", "canonical_id": "HP:0030148", "evidence_id": "E_55"},
            ],
        )

    # 3. Check Spelling Ambiguity or multi-ontology ambiguity in ambiguous_terms.parquet when score not exact curated
    if clar is None and span.spelling_fix and span.spelling_fix.is_ambiguous:
        amb_reason = "AMBIGUOUS_SPELLING_CORRECTION"
        clar = ClarificationRequest(
            clarification_id=f"clar_spell_{span.orig_start}",
            trigger_text=span.orig_text,
            reason=amb_reason,
            prompt=f"Did you mean {' or '.join(span.spelling_fix.competing_candidates)} instead of '{span.orig_text}'?",
            options=[{"label": w} for w in span.spelling_fix.competing_candidates],
        )

    if clar is None and q_low in index.ambiguous_surface_set and not any(c.source == "curated_core" for c in candidates):
        amb_info = index.ambiguous_surface_set[q_low]
        if int(amb_info["candidate_count"]) >= 3 and len(candidates) >= 2 and (candidates[0].lexical_score - candidates[1].lexical_score) < 0.05:
            amb_reason = f"MULTI_CONCEPT_ALIAS_{amb_info['candidate_count']}"
            clar = ClarificationRequest(
                clarification_id=f"clar_lex_{span.orig_start}",
                trigger_text=span.orig_text,
                reason=amb_reason,
                prompt=f"'{span.orig_text}' matches multiple medical concepts; please select the closest meaning.",
                options=[{"label": c.preferred_term, "canonical_id": c.canonical_id} for c in candidates[:4]],
            )

    if clar is not None:
        for c in candidates:
            c.ambiguity_status = "AMBIGUOUS_CLARIFICATION_REQUIRED"

    return candidates[:5], clar, amb_reason
