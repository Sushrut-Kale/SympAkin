"""Multilingual Hybrid Medical Entity Extraction, Canonical Linking, & Disagreement Detection.

Combines:
1. Native-language / Romanized / colloquial terminology matching (clause-scoped!)
2. Transliteration-aware matching
3. Local translation interpretation (when provided)
4. Anatomy + laterality + numeric/unit attribute linking
5. Multilingual emergency safety phrase detection (never suppresses potential red flags!)

Never mutates backend evidence ledgers or auto-confirms proposals.
When native extraction and translated extraction disagree, preserves both and requests clarification!
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from nlp.multilingual.context.assertion_and_context import ClauseContext, analyze_utterance_clauses
from nlp.multilingual.normalization.normalizer import normalize_text
from nlp.multilingual.terminology.lexicon_seed import (
    CURATED_ANATOMY_LABELS,
    CURATED_EVIDENCE_LEXICON,
    MULTILINGUAL_EMERGENCY_RULES,
)

# Maps anatomical region keywords -> VERIFIED DDXPlus E_55 V_* pain location tokens
# Audited directly against artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json (V8.0 P0 fix!)
_ANATOMY_TO_E55_HINT: dict[str, str] = {
    "head_scalp": "V_62",             # top of the head
    "forehead": "V_89",               # forehead
    "chest_center": "V_101",          # upper chest
    "chest_left": "V_56",             # side of the chest(L)
    "chest_right": "V_55",            # side of the chest(R)
    "abdomen_upper_center": "V_197",  # epigastric
    "abdomen_center": "V_187",        # belly
    "throat_anterior_neck": "V_148",  # pharynx
    "back_upper": "V_39",             # thoracic spine
    "back_lower": "V_40",             # lumbar spine
    "shoulder_left": "V_195",         # shoulder(L)
    "shoulder_right": "V_194",        # shoulder(R)
    "hand_left": "V_143",             # palm(L)
    "hand_right": "V_142",            # palm(R)
    "knee_left": "V_93",              # knee(L)
    "knee_right": "V_92",             # knee(R)
    "foot_left": "V_73",              # dorsal aspect of the foot(L)
    "foot_right": "V_72",             # dorsal aspect of the foot(R)
}


def _term_pattern(term: str) -> re.Pattern[str]:
    is_deva = any(0x0900 <= ord(c) <= 0x097F for c in term)
    if is_deva:
        return re.compile(rf"(?<![\u0900-\u097F]){re.escape(term)}(?![\u0900-\u097F])")
    return re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)


# Precompile terminology patterns longest-first through normalize_text() so nukta/Unicode variants match identically!
_COMPILED_LEXICON: list[tuple[str, re.Pattern[str], dict[str, Any]]] = []
for _entry in CURATED_EVIDENCE_LEXICON:
    _terms = [
        _entry["en_preferred"],
        _entry["hi_preferred"],
        _entry["mr_preferred"],
        *_entry.get("hi_synonyms", []),
        *_entry.get("mr_synonyms", []),
        *_entry.get("romanized_variants", []),
        *_entry.get("colloquial_variants", []),
    ]
    _normed = [normalize_text(t).normalized_text.strip() for t in _terms if t and t.strip()]
    for _t in dict.fromkeys(x for x in (*_terms, *_normed) if x and x.strip()):
        _COMPILED_LEXICON.append((_t.strip(), _term_pattern(_t.strip()), _entry))
_COMPILED_LEXICON.sort(key=lambda x: -len(x[0]))

_COMPILED_ANATOMY: list[tuple[str, re.Pattern[str], str]] = []
for _rid, _info in CURATED_ANATOMY_LABELS.items():
    for _t in (_info["hi"], _info["mr"], *_info.get("roman", [])):
        _nt = normalize_text(_t).normalized_text.strip()
        for _v in dict.fromkeys((_t.strip(), _nt)):
            if _v:
                _COMPILED_ANATOMY.append((_v, _term_pattern(_v), _rid))
_COMPILED_ANATOMY.sort(key=lambda x: -len(x[0]))


@dataclass(frozen=True)
class MultilingualEntityProposal:
    canonical_id: str
    preferred_en: str
    matched_text: str
    clause_text: str
    presence_status: str   # PRESENT | ABSENT | UNCERTAIN | UNKNOWN
    temporality: str       # CURRENT | HISTORICAL | HYPOTHETICAL
    experiencer: str       # PATIENT | FAMILY
    laterality: str | None
    anatomy_region_id: str | None
    value_hint: str | None
    mapping_relation: str
    ambiguity_status: str
    extraction_source: str  # native_lexicon | transliterated_lexicon | translation_bridge | semantic_retrieval
    confidence: float
    eligible_for_active_reasoning: bool
    requires_confirmation: bool = True
    requires_clarification: bool = False
    clarification_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "canonical_id": self.canonical_id,
            "preferred_en": self.preferred_en,
            "matched_text": self.matched_text,
            "clause_text": self.clause_text,
            "presence_status": self.presence_status,
            "temporality": self.temporality,
            "experiencer": self.experiencer,
            "laterality": self.laterality,
            "anatomy_region_id": self.anatomy_region_id,
            "value_hint": self.value_hint,
            "mapping_relation": self.mapping_relation,
            "ambiguity_status": self.ambiguity_status,
            "extraction_source": self.extraction_source,
            "confidence": round(self.confidence, 3),
            "eligible_for_active_reasoning": self.eligible_for_active_reasoning,
            "requires_confirmation": True,  # INVARIANT: never auto-commit!
            "requires_clarification": self.requires_clarification,
            "clarification_reason": self.clarification_reason,
        }


@dataclass(frozen=True)
class SafetyFlagMatch:
    rule_id: str
    matched_trigger: str
    uncertain_language: bool = False


def detect_multilingual_safety_flags(text: str, clause_contexts: list[ClauseContext] | None = None) -> list[SafetyFlagMatch]:
    """Conservative multilingual red-flag detector aligned with backend/app/safety/screener.py.

    Never silently suppresses a potential red flag if language or negation scope is uncertain.
    """
    clauses = clause_contexts if clause_contexts is not None else analyze_utterance_clauses(text)
    flags: list[SafetyFlagMatch] = []
    seen: set[str] = set()
    low_all = (text or "").lower()

    # Track unnegated combo matches across clauses
    for rule in MULTILINGUAL_EMERGENCY_RULES:
        rid = rule["rule_id"]
        hit = None
        uncertain_hit = False
        for cl in clauses:
            if cl.experiencer == "FAMILY" or cl.temporality in ("HISTORICAL", "HYPOTHETICAL"):
                continue
            c_low = cl.text.lower()
            for kw in (*rule.get("hi_any", []), *rule.get("mr_any", []), *rule.get("roman_any", [])):
                kw_low = normalize_text(kw).normalized_text.lower()
                if kw_low in c_low:
                    # CRITICAL SAFETY FIX (V8.0 hardened): phrases expressing inability to perform a vital function
                    # ("cannot breathe", "सांस नहीं ले पा रहा", "श्वास घेता येत नाही", "saans nahi le pa raha",
                    # "shwas gheta yet nahi", "bolta yet nahi") denote EMERGENCY, NEVER "denies symptom"!
                    inherently_negated_emergency = any(
                        n in kw_low for n in ("नहीं", "नाही", "nahi", "naahi", "cannot", "unable", "yet nahi", "pa raha", "pa rahi", "aa rahi", "ruk rahi")
                    )
                    if cl.presence_status == "ABSENT" and not inherently_negated_emergency:
                        continue
                    hit = kw
                    uncertain_hit = cl.presence_status in ("UNCERTAIN", "UNKNOWN")
                    break
            if hit:
                break

        if not hit and rule.get("combo_a") and rule.get("combo_b"):
            # Require neither part strictly ABSENT in its owning clause
            has_a = has_b = False
            a_unc = b_unc = False
            a_kw = b_kw = ""
            for cl in clauses:
                if cl.experiencer == "FAMILY" or cl.temporality in ("HISTORICAL", "HYPOTHETICAL"):
                    continue
                if cl.presence_status == "ABSENT":
                    continue
                c_low = cl.text.lower()
                for ka in rule["combo_a"]:
                    if ka.lower() in c_low:
                        has_a = True
                        a_kw = ka
                        a_unc = a_unc or cl.presence_status in ("UNCERTAIN", "UNKNOWN")
                        break
                for kb in rule["combo_b"]:
                    if kb.lower() in c_low:
                        has_b = True
                        b_kw = kb
                        b_unc = b_unc or cl.presence_status in ("UNCERTAIN", "UNKNOWN")
                        break
            if has_a and has_b:
                hit = f"{a_kw} + {b_kw}"
                uncertain_hit = a_unc or b_unc

        if hit and rid not in seen:
            seen.add(rid)
            flags.append(SafetyFlagMatch(rid, hit, uncertain_hit))

    # Fallback check on full text if clause split broke a compound/vital-inability phrase
    # (still respects single-clause FAMILY / HISTORICAL / HYPOTHETICAL exclusion when only 1 non-active clause)
    active_any = any(cl.experiencer == "PATIENT" and cl.temporality == "CURRENT" for cl in clauses)
    if not flags and active_any:
        for rule in MULTILINGUAL_EMERGENCY_RULES:
            for kw in (*rule.get("hi_any", []), *rule.get("mr_any", []), *rule.get("roman_any", [])):
                kw_low = kw.lower()
                is_inability = any(n in kw_low for n in ("नहीं", "नाही", "nahi", "naahi", "cannot", "unable", "रक्ताची उलटी", "खून की उल्टी"))
                if is_inability and kw_low in low_all:
                    flags.append(SafetyFlagMatch(rule["rule_id"], kw, False))
                    break
            if flags:
                break
    return flags


def _detect_clause_anatomy(clause_text: str, laterality: str | None) -> str | None:
    # Prefer lateralized region match cleanly (patient perspective!) — NEVER silently invent LEFT when unspecified!
    # Includes Marathi locative (-यात/-ात) & Hindi oblique (-े/-ों) inflections!
    low = clause_text.lower()
    if any(k in low for k in ("खांदा", "खांद्या", "कंधा", "कंधे", "कंधों", "khanda", "khandya", "kandha", "kandhe", "shoulder")):
        return "shoulder_right" if laterality == "RIGHT" else ("shoulder_left" if laterality == "LEFT" else None)
    if any(k in low for k in ("हात", "हाता", "हाथ", "हाथों", "haat", "haath", "hand", "arm")):
        return "hand_right" if laterality == "RIGHT" else ("hand_left" if laterality == "LEFT" else None)
    if any(k in low for k in ("गुडघा", "गुडघे", "गुडघ्या", "घुटना", "घुटने", "घुटनों", "gudgha", "gudghya", "ghutna", "ghutne", "knee")):
        return "knee_right" if laterality == "RIGHT" else ("knee_left" if laterality == "LEFT" else None)
    if any(k in low for k in ("पाय", "पाया", "पैर", "पैरों", "paay", "pair", "leg", "foot")):
        return "foot_right" if laterality == "RIGHT" else ("foot_left" if laterality == "LEFT" else None)
    if any(k in low for k in ("छाती", "सीने", "सीना", "chhati", "seene", "chest")):
        return "chest_right" if laterality == "RIGHT" else ("chest_left" if laterality == "LEFT" else "chest_center")
    for _, pat, rid in _COMPILED_ANATOMY:
        if pat.search(clause_text):
            return rid
    return None


def extract_from_text_lexicon(
    text: str,
    extraction_source: str = "native_lexicon",
) -> list[MultilingualEntityProposal]:
    """Extract clause-scoped canonical symptom proposals without mutating any state."""
    clauses = analyze_utterance_clauses(text)
    proposals: list[MultilingualEntityProposal] = []
    seen_keys: set[tuple[str, str, str, str]] = set()

    for cl in clauses:
        occupied: list[tuple[int, int]] = []
        anatomy_rid = _detect_clause_anatomy(cl.text, cl.laterality)

        for term, pat, entry in _COMPILED_LEXICON:
            m = pat.search(cl.text)
            if not m:
                continue
            s, e = m.start(), m.end()
            if any(not (e <= os_ or s >= oe_) for os_, oe_ in occupied):
                continue
            occupied.append((s, e))

            cid = entry["canonical_id"]
            # Avoid emitting generic pain E_53 if specific E_55 (localized pain) or E_144 (muscle pain) already matched inside same clause
            if cid == "E_53" and any(p.canonical_id in ("E_55", "E_144") and p.clause_text == cl.text for p in proposals):
                continue

            is_active = (
                cid.startswith("E_")
                and cl.experiencer == "PATIENT"
                and cl.temporality == "CURRENT"
            )
            needs_clar = (
                entry.get("ambiguity_status", "").startswith(("AMBIGUOUS", "NEEDS_LOCATION"))
                or cid.startswith("UNMAPPED_")
                or cl.presence_status == "UNCERTAIN"
                or (cl.temporality == "HYPOTHETICAL")
            )
            clar_reason = None
            if cl.temporality == "HYPOTHETICAL":
                clar_reason = "Hypothetical statement — confirm whether symptom is currently present."
            elif cl.experiencer == "FAMILY":
                clar_reason = "Family history mention — not recorded as a current patient symptom."
            elif cl.temporality == "HISTORICAL":
                clar_reason = "Historical/resolved symptom — confirm whether still present."
            elif cl.presence_status == "UNCERTAIN":
                clar_reason = "Uncertain symptom wording — patient clarification requested."
            elif entry.get("ambiguity_status", "").startswith("AMBIGUOUS"):
                clar_reason = f"Ambiguous expression ({entry['ambiguity_status']}); please clarify."
            elif entry.get("ambiguity_status", "").startswith("NEEDS_LOCATION"):
                clar_reason = "Please specify the affected body location."

            vhint = entry.get("default_value_hint")
            if cid in ("E_53", "E_55") and not vhint and anatomy_rid:
                vhint = _ANATOMY_TO_E55_HINT.get(anatomy_rid)

            dedup_key = (cid, cl.presence_status, cl.temporality, cl.experiencer)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            # Inherently negative clinical concepts (e.g., "गंध नहीं" = E_103 loss of smell,
            # "भूक लागत नाही" = E_161 loss of appetite) mean the LOSS is PRESENT, not ABSENT!
            matched_low = m.group(0).lower()
            effective_status = cl.presence_status
            if cid in ("E_103", "E_161") and cl.presence_status == "ABSENT":
                if any(tok in matched_low for tok in ("नहीं", "नाही", "nahi", " न ")):
                    effective_status = "PRESENT"

            proposals.append(MultilingualEntityProposal(
                canonical_id=cid,
                preferred_en=entry["en_preferred"],
                matched_text=m.group(0),
                clause_text=cl.text,
                presence_status=effective_status,
                temporality=cl.temporality,
                experiencer=cl.experiencer,
                laterality=cl.laterality,
                anatomy_region_id=anatomy_rid,
                value_hint=vhint,
                mapping_relation=entry["mapping_relation"],
                ambiguity_status=entry["ambiguity_status"],
                extraction_source=extraction_source,
                confidence=0.90 if extraction_source == "native_lexicon" else 0.78,
                eligible_for_active_reasoning=is_active,
                requires_confirmation=True,
                requires_clarification=needs_clar,
                clarification_reason=clar_reason,
            ))
    return proposals


def reconcile_native_and_translated(
    native_props: list[MultilingualEntityProposal],
    translated_props: list[MultilingualEntityProposal],
) -> tuple[list[MultilingualEntityProposal], list[dict[str, Any]]]:
    """Merge native and translated proposals WITHOUT silently discarding polarity/concept disagreements."""
    merged: list[MultilingualEntityProposal] = []
    disagreements: list[dict[str, Any]] = []
    by_id_native = {p.canonical_id: p for p in native_props}
    by_id_trans = {p.canonical_id: p for p in translated_props}
    all_ids = list(dict.fromkeys([*by_id_native.keys(), *by_id_trans.keys()]))

    for cid in all_ids:
        np_ = by_id_native.get(cid)
        tp_ = by_id_trans.get(cid)
        if np_ and tp_:
            if np_.presence_status != tp_.presence_status or np_.laterality != tp_.laterality:
                disagreements.append({
                    "canonical_id": cid,
                    "native_presence": np_.presence_status,
                    "translated_presence": tp_.presence_status,
                    "native_laterality": np_.laterality,
                    "translated_laterality": tp_.laterality,
                    "action": "REQUEST_CLARIFICATION_DO_NOT_SILENTLY_MERGE",
                })
                # Preserve BOTH interpretations marked requires_clarification=True!
                merged.append(MultilingualEntityProposal(
                    **{**np_.__dict__, "requires_clarification": True,
                       "clarification_reason": f"Native ({np_.presence_status}) and translated ({tp_.presence_status}) interpretations disagree; please confirm."}
                ))
            else:
                merged.append(np_)
        elif np_:
            merged.append(np_)
        elif tp_:
            merged.append(MultilingualEntityProposal(
                **{**tp_.__dict__, "requires_clarification": True,
                   "clarification_reason": tp_.clarification_reason or "Derived via local translation bridge; please verify carefully."}
            ))
    return merged, disagreements
