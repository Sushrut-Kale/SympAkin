"""Hybrid Canonical Candidate Ranker & Hard-Negative Protection (Sections 13 & 14)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from nlp.entity_linking.linker import HARD_NEGATIVE_CLUSTERS
from nlp.hybrid.multichannel_retriever import MultiChannelCandidate

LATERALITY_TERMS = ("left", "right", "bilateral")

ANATOMICAL_GROUPS: dict[str, str] = {
    "chest": "THORAX", "heart": "THORAX", "lung": "THORAX", "breast": "THORAX",
    "head": "HEAD", "temple": "HEAD", "sinus": "HEAD", "ear": "HEAD", "eye": "HEAD",
    "stomach": "ABDOMEN", "abdomen": "ABDOMEN", "belly": "ABDOMEN", "epigastric": "ABDOMEN",
    "knee": "LOWER_LIMB", "leg": "LOWER_LIMB", "ankle": "LOWER_LIMB", "foot": "LOWER_LIMB",
    "arm": "UPPER_LIMB", "shoulder": "UPPER_LIMB", "wrist": "UPPER_LIMB", "hand": "UPPER_LIMB",
    "back": "BACK", "neck": "NECK", "throat": "THROAT", "urin": "URINARY", "bladder": "URINARY",
}

# Extended clinical confusion & directional antonym safeguards (Section 14 + V4.0-E-R)
EXTENDED_HARD_NEGATIVE_PAIRS: tuple[tuple[set[str], set[str], str], ...] = (
    ({"dizziness", "dizzy", "lightheadedness"}, {"vertigo", "spinning"}, "Do you feel as though you or your surroundings are spinning (vertigo), or lightheaded/unsteady (dizziness)?"),
    ({"nausea", "queasy", "sick to stomach"}, {"vomiting", "throwing up", "emesis"}, "Are you feeling nauseous only, or have you actually vomited?"),
    ({"chest pain", "sharp chest pain"}, {"chest tightness", "chest pressure"}, "Is it pain/aching in your chest, or tightness/pressure?"),
    ({"fatigue", "tiredness", "exhaustion"}, {"muscle weakness", "weakness"}, "Is this generalized tiredness/fatigue, or specific weakness in your muscles?"),
    ({"shortness of breath", "dyspnea", "difficulty breathing"}, {"nasal congestion", "blocked nose", "stuffy nose"}, "Is your breathing difficulty in your chest/lungs, or just a blocked nose?"),
    ({"frequent urination", "polyuria", "urinating often"}, {"painful urination", "dysuria", "burning urination"}, "Are you urinating more frequently, or experiencing pain/burning when urinating?"),
    ({"joint pain", "arthralgia"}, {"muscle pain", "myalgia"}, "Is the pain inside your joints, or in your muscles?"),
    ({"loss of appetite", "anorexia"}, {"weight loss"}, "Are you experiencing reduced appetite, unintentional weight loss, or both?"),
    ({"fever", "pyrexia", "high temperature"}, {"feeling hot", "flushing", "warmth"}, "Have you measured an elevated fever on a thermometer, or do you only feel warm?"),
    ({"diarrhea", "loose stools"}, {"constipation", "hard stools"}, "Are you having loose/watery stools (diarrhea), or difficulty passing stools (constipation)?"),
    ({"weight loss", "losing weight"}, {"weight gain", "gaining weight"}, "Are you experiencing unintentional weight loss or weight gain?"),
    ({"hypertension", "high blood pressure"}, {"hypotension", "low blood pressure"}, "Is your blood pressure elevated (hypertension) or abnormally low (hypotension)?"),
    ({"tachycardia", "fast heart rate"}, {"bradycardia", "slow heart rate"}, "Is your heart rate unusually fast or unusually slow?"),
    ({"coughing up blood", "hemoptysis"}, {"vomiting blood", "hematemesis"}, "Is the blood coming up when you cough, or when you vomit?"),
)

DIRECTIONAL_ANTONYM_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("hyper", "hypo", "Could you confirm whether the condition involves excess (hyper-) or deficiency (hypo-)?"),
    ("high", "low", "Could you confirm whether the level is high or low?"),
    ("increased", "decreased", "Could you clarify whether this symptom has increased or decreased?"),
    ("dry", "productive", "Is your cough dry, or producing phlegm/mucus?"),
    ("acute", "chronic", "Is this a sudden recent symptom (acute) or long-standing (chronic)?"),
)


@dataclass
class RankedConceptResult:
    candidates: list[dict[str, Any]]
    top_candidate: dict[str, Any] | None
    ranking_confidence: float
    top1_top2_margin: float
    hard_negative_triggered: bool
    laterality_conflict: bool
    anatomical_conflict: bool
    clarification_needed: bool
    clarification_prompt: str | None
    clarification_reason: str | None
    score_semantics: str = "HYBRID_RANKING_SCORE_NOT_DISEASE_PROBABILITY"


def _extract_laterality(text: str) -> str | None:
    tl = text.lower()
    for lat in LATERALITY_TERMS:
        if re.search(rf"\b{lat}\b", tl):
            return lat
    return None


def _extract_anatomy(text: str) -> str | None:
    tl = text.lower()
    for kw, grp in ANATOMICAL_GROUPS.items():
        if kw in tl:
            return grp
    return None


def _check_hard_negative_pair(query_low: str, cand_low: str) -> str | None:
    for group_a, group_b, prompt in EXTENDED_HARD_NEGATIVE_PAIRS:
        in_a_q = any(t in query_low for t in group_a)
        in_b_c = any(t in cand_low for t in group_b)
        in_b_q = any(t in query_low for t in group_b)
        in_a_c = any(t in cand_low for t in group_a)
        if (in_a_q and in_b_c and not in_b_q) or (in_b_q and in_a_c and not in_a_q):
            return prompt
    for a_tok, b_tok, prompt in DIRECTIONAL_ANTONYM_PAIRS:
        has_aq = bool(re.search(rf"\b{a_tok}", query_low))
        has_bq = bool(re.search(rf"\b{b_tok}", query_low))
        has_ac = bool(re.search(rf"\b{a_tok}", cand_low))
        has_bc = bool(re.search(rf"\b{b_tok}", cand_low))
        if (has_aq and has_bc and not has_bq and not has_ac) or (has_bq and has_ac and not has_aq and not has_bc):
            return prompt
    return None


def rank_candidates(
    query: str,
    candidates: list[MultiChannelCandidate],
    expected_entity_type: str | None = None,
    has_dense: bool = True,
) -> RankedConceptResult:
    """Apply transparent hybrid multi-feature scoring + strict hard-negative & anatomical guards."""
    q_low = query.strip().lower()
    q_lat = _extract_laterality(q_low)
    q_anat = _extract_anatomy(q_low)

    scored: list[dict[str, Any]] = []
    any_hn_prompt: str | None = None
    any_lat_conflict = False
    any_anat_conflict = False

    for c in candidates:
        c_name_low = f"{c.canonical_name} {c.surface_text}".lower()
        c_lat = _extract_laterality(c_name_low)
        c_anat = _extract_anatomy(c_name_low)

        # Strict laterality veto penalty ("left chest" vs "right chest")
        lat_mismatch = bool(q_lat and c_lat and q_lat != c_lat)
        # Strict anatomical region veto ("chest" vs "abdomen" / "head")
        anat_mismatch = bool(q_anat and c_anat and q_anat != c_anat)
        hn_prompt = _check_hard_negative_pair(q_low, c_name_low)

        if lat_mismatch:
            any_lat_conflict = True
        if anat_mismatch:
            any_anat_conflict = True

        # Entity type & curated reliability weights (dev-tuned V4.0-E-R ranking improvements)
        type_match = 1.0 if (expected_entity_type and c.entity_type == expected_entity_type) else 0.0
        src_low = c.source_dataset_id.lower()
        if any(k in src_low for k in ("curated", "ddxplus", "symptom_ontology", "hpo")):
            source_rel = 1.0
        elif "mondo" in src_low or "mesh" in src_low:
            source_rel = 0.72
        else:
            source_rel = 0.30  # CHV secondary lay terms

        q_toks = set(re.findall(r"[a-z0-9]+", q_low))
        c_toks = set(re.findall(r"[a-z0-9]+", c.canonical_name.lower()))
        tok_jacc = (len(q_toks & c_toks) / max(1, len(q_toks | c_toks))) if (q_toks and c_toks) else 0.0

        rrf = sum(1.0 / (25.0 + rk) for rk in c.channel_ranks.values())
        if has_dense:
            raw_score = (
                (0.55 if c.exact_canonical else 0.0)
                + (0.48 if c.exact_alias else 0.0)
                + (0.30 if c.abbreviation_hit else 0.0)
                + 0.68 * c.dense_cosine
                + 0.14 * c.bm25_score
                + 0.10 * c.fuzz_score
                + 0.12 * tok_jacc
                + 0.04 * c.char_jaccard
                + 0.12 * min(1.0, rrf * 8.0)
                + 0.10 * type_match
                + 0.08 * source_rel
            )
        else:
            raw_score = (
                (0.55 if c.exact_canonical else 0.0)
                + (0.48 if c.exact_alias else 0.0)
                + (0.32 if c.abbreviation_hit else 0.0)
                + 0.44 * c.bm25_score
                + 0.26 * c.fuzz_score
                + 0.14 * tok_jacc
                + 0.10 * c.char_jaccard
                + 0.14 * min(1.0, rrf * 8.0)
                + 0.10 * type_match
                + 0.09 * source_rel
            )

        # Penalize cross-laterality, cross-anatomy, and hard-negative mismatches regardless of high cosine!
        penalty = 0.0
        if lat_mismatch:
            penalty += 0.55
        if anat_mismatch:
            penalty += 0.45
        if hn_prompt is not None:
            penalty += 0.45

        norm_score = round(max(0.0, min(1.0, raw_score - penalty)), 4)

        scored.append({
            "concept_id": c.concept_id,
            "canonical_name": c.canonical_name,
            "surface_text": c.surface_text,
            "entity_type": c.entity_type,
            "source_dataset_id": c.source_dataset_id,
            "license_tier": c.license_tier,
            "channels": sorted(c.channels),
            "hybrid_score": norm_score,
            "features": {
                "exact_canonical": c.exact_canonical,
                "exact_alias": c.exact_alias,
                "abbreviation_hit": c.abbreviation_hit,
                "bm25": c.bm25_score,
                "fuzz": c.fuzz_score,
                "dense_cosine": c.dense_cosine,
                "type_match": type_match,
                "source_reliability": source_rel,
                "laterality_mismatch": lat_mismatch,
                "anatomy_mismatch": anat_mismatch,
                "hard_negative_flagged": hn_prompt is not None,
            },
            "hard_negative_prompt": hn_prompt,
        })

    scored.sort(key=lambda x: (-x["hybrid_score"], -int(x["features"]["exact_canonical"]), -int(x["features"]["exact_alias"])))

    top1 = scored[0] if scored else None
    top2_sc = scored[1]["hybrid_score"] if len(scored) > 1 else 0.0
    margin = round((top1["hybrid_score"] - top2_sc) if top1 else 0.0, 4)

    hn_triggered = False
    clar_needed = False
    clar_reason = None
    clar_prompt = None

    UNDERSPECIFIED_CLINICAL_TERMS = frozenset({
        "pain", "ache", "pressure", "spot", "spots", "discharge", "swelling", "lump",
        "bleeding", "spasm", "cramps", "numbness", "tingling", "weakness", "rash", "ms",
        "cold", "attack", "fit", "block", "shock", "strain", "burn", "tear", "stone", "mass",
    })
    exact_distinct_names = {
        c["canonical_name"].strip().lower()
        for c in scored
        if c["features"]["exact_canonical"] or c["features"]["exact_alias"]
    }
    exact_distinct_cids = {
        c["concept_id"]
        for c in scored
        if c["features"]["exact_canonical"] or c["features"]["exact_alias"]
    }
    has_exact_canonical = bool(top1 and top1["features"]["exact_canonical"])
    is_exact = bool(top1 and (top1["features"]["exact_canonical"] or top1["features"]["exact_alias"]))
    multi_sense_ambig = (not has_exact_canonical and len(exact_distinct_names) > 1) or (q_low in UNDERSPECIFIED_CLINICAL_TERMS)

    if top1 and top1["hard_negative_prompt"]:
        hn_triggered = True
        clar_needed = True
        clar_reason = "HARD_NEGATIVE_CLINICAL_DISTINCTION"
        clar_prompt = top1["hard_negative_prompt"]
    elif multi_sense_ambig:
        clar_needed = True
        clar_reason = "AMBIGUOUS_UNDERSPECIFIED_CONCEPT"
        seen_nm: set[str] = set()
        alt_names = []
        for c in scored:
            cn = c["canonical_name"].strip().lower()
            if cn not in seen_nm:
                seen_nm.add(cn)
                alt_names.append(c["canonical_name"])
        clar_prompt = f"Could you specify more precisely what you mean by '{query}' ({' vs '.join(alt_names[:3])})?"
    elif top1 and not is_exact and (
        top1["hybrid_score"] < 0.56
        or (has_dense and top1["features"]["dense_cosine"] < 0.58)
    ):
        clar_needed = True
        clar_reason = "LOW_RANKING_CONFIDENCE"
        clar_prompt = f"Could you describe '{query}' in more detail (where it is and what it feels like)?"
    elif top1 and not is_exact and len(scored) > 1 and margin < 0.055:
        # Narrow margin between distinct canonical symptoms requires neutral clarification
        if top1["canonical_name"].strip().lower() != scored[1]["canonical_name"].strip().lower():
            clar_needed = True
            clar_reason = "AMBIGUOUS_MULTI_CANDIDATE_MARGIN"
            clar_prompt = f"When you mention '{query}', do you mean '{top1['canonical_name']}' or '{scored[1]['canonical_name']}'?"

    return RankedConceptResult(
        candidates=scored,
        top_candidate=top1,
        ranking_confidence=top1["hybrid_score"] if top1 else 0.0,
        top1_top2_margin=margin,
        hard_negative_triggered=hn_triggered,
        laterality_conflict=any_lat_conflict,
        anatomical_conflict=any_anat_conflict,
        clarification_needed=clar_needed,
        clarification_prompt=clar_prompt,
        clarification_reason=clar_reason,
    )
