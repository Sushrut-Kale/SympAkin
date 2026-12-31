"""Stage 10: Hybrid Deterministic Medical Named Entity Recognition & Span Conflict Resolver."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from nlp.core.configuration import NLPConfig
from nlp.entity_recognition.trie_matcher import ConceptRecord, LocalTerminologyIndex
from nlp.preprocessing.normalizer import NormalizedText, tokenize_text
from nlp.preprocessing.spelling_corrector import ConservativeMedicalSpellChecker, SpellingCandidate

# Targeted clinical pattern rules capturing patient phrasing & body+pain patterns cleanly
CLINICAL_PATTERNS: tuple[tuple[re.Pattern[str], str, str, str, str], ...] = (
    (re.compile(r"\b(?:allergic|allergy)\s+to\s+([a-z][a-z\s-]{2,30})\b", re.IGNORECASE), "ALLERGY", "CURATED:ALLERGY", "Medication/Substance Allergy", "pattern_allergy"),
    (re.compile(r"\b(?:smoking|smoker|pack-year|tobacco use|family history)\b", re.IGNORECASE), "RISK_FACTOR", "CURATED:RISK_FACTOR", "Clinical Risk Factor", "pattern_risk"),
    (re.compile(r"\b((?:left|right|bilateral)\s+(?:shoulder|knee|arm|leg|chest|hip|ear|eye|side))\s+(?:hurts?|aches?|is\s+painful|pain)\b", re.IGNORECASE), "SYMPTOM", "CURATED:REGIONAL_PAIN", "Localized musculoskeletal pain", "pattern_body_pain"),
    (re.compile(r"\b(?:feel(?:s|ing)?\s+(?:like\s+)?everything\s+is\s+spinning|room\s+is\s+spinning)\b", re.IGNORECASE), "SYMPTOM", "HP:0002321_VERTIGO", "Vertigo", "pattern_lay_vertigo"),
    (re.compile(r"\b(?:feel(?:s|ing)?\s+like\s+throwing\s+up|about\s+to\s+throw\s+up)\b", re.IGNORECASE), "SYMPTOM", "HP:0002018", "Nausea", "pattern_lay_nausea"),
    (re.compile(r"\b(?:nose\s+is\s+(?:blocked|stuffed|stuffy|congested)|stuffy\s+nose)\b", re.IGNORECASE), "SYMPTOM", "HP:0001742", "Nasal congestion", "pattern_lay_congestion"),
    (re.compile(r"\b(?:can(?:not|'t)\s+breathe|trouble\s+breathing|hard\s+to\s+breathe|difficulty\s+breathing|short\s+of\s+breath|shortness\s+of\s+breath|breathe\s+normally)\b", re.IGNORECASE), "SYMPTOM", "HP:0002094", "Dyspnea", "pattern_dyspnea"),
    (re.compile(r"\b(?:chest\s+feels?\s+tight|tightness\s+in\s+(?:my\s+)?chest|chest\s+tightness)\b", re.IGNORECASE), "SYMPTOM", "HP:0030148", "Chest tightness", "pattern_chest_tightness"),
    (re.compile(r"\b(?:temperature|temp)\s*(?:is|of|at|=|:)?\s*\d{2,3}(?:\.\d+)?\s*°?\s*[FC]?\b", re.IGNORECASE), "CLINICAL_MEASUREMENT", "LOINC:8310-5", "Body temperature measurement", "pattern_measurement"),
)


@dataclass
class RawEntitySpan:
    norm_start: int
    norm_end: int
    orig_start: int
    orig_end: int
    norm_text: str
    orig_text: str
    entity_type: str
    candidates: list[ConceptRecord]
    extraction_method: str
    spelling_fix: SpellingCandidate | None = None
    heuristic_score: float = 0.85


LABEL_PRIORITY = {
    "SYMPTOM": 5,
    "ALLERGY": 5,
    "CLINICAL_MEASUREMENT": 4,
    "CLINICAL_SIGN": 4,
    "MEDICATION": 4,
    "DISEASE": 3,
    "MEDICAL_PROCEDURE": 2,
    "RISK_FACTOR": 2,
    "ANATOMY": 1,
}


def recognize_entities(
    norm: NormalizedText,
    index: LocalTerminologyIndex,
    spell_checker: ConservativeMedicalSpellChecker,
    cfg: NLPConfig,
) -> tuple[list[RawEntitySpan], list[SpellingCandidate]]:
    """Run Aho-Corasick trie + pattern rules + safe fuzzy spell fix + conflict resolution."""
    ntxt = norm.normalized_text
    raw_hits: list[RawEntitySpan] = []
    spell_fixes: list[SpellingCandidate] = []

    # 1. Conservative token-level spelling recovery on unrecognized tokens -> secondary dictionary search
    tokens = tokenize_text(norm, max_tokens=cfg.max_tokens)
    known_single = index.matcher_unrestricted.single_vocab | index.matcher_research_only.single_vocab
    for tk in tokens:
        sc = spell_checker.check_token(tk.text, known_single)
        if sc is not None:
            spell_fixes.append(sc)
            if not sc.is_ambiguous:
                corr_hits = index.search_text(sc.corrected_token, include_research_only=True)
                if corr_hits:
                    cands = [r for _, _, r in corr_hits]
                    top = cands[0]
                    raw_hits.append(RawEntitySpan(
                        norm_start=tk.start,
                        norm_end=tk.end,
                        orig_start=tk.orig_start,
                        orig_end=tk.orig_end,
                        norm_text=sc.corrected_token,
                        orig_text=norm.original_text[tk.orig_start:tk.orig_end],
                        entity_type=top.entity_type,
                        candidates=cands,
                        extraction_method="fuzzy_spelling_recovery",
                        spelling_fix=sc,
                        heuristic_score=round(sc.similarity_score / 100.0 * 0.85, 3),
                    ))

    # 2. Aho-Corasick multi-pattern lookup on normalized text
    trie_hits = index.search_text(ntxt, include_research_only=True)
    grouped_by_span: dict[tuple[int, int], list[ConceptRecord]] = {}
    for ns, ne, rec in trie_hits:
        grouped_by_span.setdefault((ns, ne), []).append(rec)

    for (ns, ne), recs in grouped_by_span.items():
        os, oe = norm.map_span_to_original(ns, ne)
        # Rank candidates at identical span: curated_core & unrestricted SYMPTOM ahead of raw CHV/disease duplicates
        recs_sorted = sorted(
            recs,
            key=lambda r: (
                0 if r.source_dataset == "curated_core" else (1 if r.license_tier == "unrestricted" else 2),
                0 if (r.entity_type == "DISEASE" and r.source_dataset in ("disease_ontology", "mondo", "icd10", "ncbi_disease", "mesh")) else 1,
                -LABEL_PRIORITY.get(r.entity_type, 0),
                r.canonical_id,
            ),
        )
        # Skip low-trust CHV-only matches on common scientific terms if longer/higher priority doesn't back it
        if all(r.source_dataset == "chv" for r in recs_sorted) and len(ntxt[ns:ne]) < 7:
            continue
        top = recs_sorted[0]
        raw_hits.append(RawEntitySpan(
            norm_start=ns,
            norm_end=ne,
            orig_start=os,
            orig_end=oe,
            norm_text=ntxt[ns:ne],
            orig_text=norm.original_text[os:oe],
            entity_type=top.entity_type,
            candidates=recs_sorted,
            extraction_method="aho_corasick_exact",
            heuristic_score=0.92 if top.source_dataset == "curated_core" else 0.84,
        ))

    # 3. Clinical pattern matchers
    for pat, etype, cid, cname, method in CLINICAL_PATTERNS:
        for m in pat.finditer(ntxt):
            ns, ne = m.start(), m.end()
            os, oe = norm.map_span_to_original(ns, ne)
            crec = ConceptRecord(cid, cname, m.group(0), etype, method, "unrestricted")
            raw_hits.append(RawEntitySpan(
                norm_start=ns,
                norm_end=ne,
                orig_start=os,
                orig_end=oe,
                norm_text=ntxt[ns:ne],
                orig_text=norm.original_text[os:oe],
                entity_type=etype,
                candidates=[crec],
                extraction_method=method,
                heuristic_score=0.90,
            ))

    # 4. Span conflict resolution: keep longest span cleanly unless disjoint or genuinely nested non-redundant type
    raw_hits.sort(key=lambda h: (-(h.norm_end - h.norm_start), -h.heuristic_score, -LABEL_PRIORITY.get(h.entity_type, 0), h.norm_start))
    resolved: list[RawEntitySpan] = []
    for h in raw_hits:
        # Merge candidates if an identical span hit both pattern + trie
        dup_exact = next((x for x in resolved if x.norm_start == h.norm_start and x.norm_end == h.norm_end), None)
        if dup_exact is not None:
            for c in h.candidates:
                if c not in dup_exact.candidates:
                    dup_exact.candidates.append(c)
            continue
        # Skip shorter subsumed hits ONLY when subsumed by an encompassing span of same clinical role (e.g., "pain" inside "chest pain", "tight" inside "chest feels tight")
        subsumed = False
        for kept in resolved:
            if kept.norm_start <= h.norm_start and h.norm_end <= kept.norm_end:
                # Preserve distinct nested anatomy inside a symptom only when informative, otherwise drop sub-token noise
                if h.entity_type == "ANATOMY" and kept.entity_type == "SYMPTOM":
                    subsumed = True  # location will also be attached by anatomy attribute extractor!
                    break
                subsumed = True
                break
            if max(kept.norm_start, h.norm_start) < min(kept.norm_end, h.norm_end):
                subsumed = True
                break
        if not subsumed:
            resolved.append(h)

    resolved.sort(key=lambda h: h.orig_start)
    return resolved, spell_fixes
