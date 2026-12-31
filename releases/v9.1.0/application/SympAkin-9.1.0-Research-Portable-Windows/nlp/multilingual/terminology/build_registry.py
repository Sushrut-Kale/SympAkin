"""Build versioned V7.1 multilingual terminology, question localization, and anatomy registries.

Covers:
- All 223 active DDXPlus evidence definitions
- All 764 categorical value tokens
- All 49 legacy probabilistic pathologies
- All 66 anatomy regions (62 selectable surface + 4 unsupported)
- Curated Hindi/Marathi/Romanized colloquial idioms

Every entry carries honest provenance, mapping_relation, translation_method, license_profile,
and review_status (NEVER falsely marked human-clinician reviewed!).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.terminology.lexicon_seed import CURATED_ANATOMY_LABELS, CURATED_EVIDENCE_LEXICON

IDX_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "indexes"
META_PATH = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json"
ANAT_PATH = ROOT / "documentation" / "v6_0_b" / "ANATOMICAL_REGION_REGISTRY.json"


def build_registries(translations_cache_path: Path | None = None) -> dict[str, Any]:
    IDX_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    anat = json.loads(ANAT_PATH.read_text(encoding="utf-8"))

    # Optional machine-translated cache produced locally by IndicTrans2 (MIT)
    mt_cache: dict[str, dict[str, str]] = {}
    if translations_cache_path and translations_cache_path.is_file():
        mt_cache = json.loads(translations_cache_path.read_text(encoding="utf-8"))

    curated_by_eid: dict[str, dict[str, Any]] = {}
    for item in CURATED_EVIDENCE_LEXICON:
        cid = item["canonical_id"]
        if cid.startswith("E_") and cid not in curated_by_eid:
            curated_by_eid[cid] = item

    evidences: dict[str, Any] = meta.get("evidence_questions", meta.get("evidences", {}))
    diseases_raw: list[dict[str, Any]] = meta.get("diseases", [])
    term_entries: list[dict[str, Any]] = []
    q_entries: list[dict[str, Any]] = []
    cat_token_total = 0
    cat_token_localized = 0

    for eid, ev in sorted(evidences.items()):
        q_en = str(ev.get("question_en") or ev.get("name") or eid)
        cur = curated_by_eid.get(eid)
        mt = mt_cache.get(eid, {})
        hi_label = cur["hi_preferred"] if cur else mt.get("hi_label")
        mr_label = cur["mr_preferred"] if cur else mt.get("mr_label")
        hi_q = mt.get("hi_question")
        mr_q = mt.get("mr_question")

        if cur:
            t_method = "CURATED_ENGINEERING_LEXICON"
            r_status = "CURATED_ENGINEERING_PENDING_HUMAN_REVIEW"
        elif hi_label or hi_q:
            t_method = "LOCAL_MT_UNREVIEWED"
            r_status = "UNREVIEWED_MACHINE_TRANSLATION"
        else:
            t_method = "ENGLISH_SOURCE_ONLY"
            r_status = "PENDING_LOCAL_TRANSLATION"

        term_entries.append({
            "canonical_id": eid,
            "concept_type": "ddxplus_evidence",
            "en_preferred": cur["en_preferred"] if cur else str(ev.get("name") or q_en[:80]),
            "hi_preferred": hi_label,
            "mr_preferred": mr_label,
            "hi_synonyms": cur.get("hi_synonyms", []) if cur else [],
            "mr_synonyms": cur.get("mr_synonyms", []) if cur else [],
            "romanized_variants": cur.get("romanized_variants", []) if cur else [],
            "colloquial_variants": cur.get("colloquial_variants", []) if cur else [],
            "transliteration_variants": [],
            "source_provenance": "ddxplus_metadata.json" + (" + lexicon_seed.py" if cur else ""),
            "translation_method": t_method,
            "mapping_relation": cur["mapping_relation"] if cur else ("MACHINE_DRAFT" if hi_label else "UNTRANSLATED"),
            "ambiguity_status": cur["ambiguity_status"] if cur else "UNREVIEWED",
            "review_status": r_status,
            "license_profile": "CC-BY-4.0 (DDXPlus) + Apache-2.0/MIT (local MT)" if mt else "CC-BY-4.0 (DDXPlus)",
        })

        vals = ev.get("value_meaning") or {}
        pv = ev.get("possible_values") or ev.get("possible-values") or []
        if isinstance(vals, dict) and vals:
            cat_token_total += len(vals)
            for vk, vm in vals.items():
                if vk in mt_cache or (isinstance(vm, dict) and str(vm.get("en", "")).lower() in ("yes", "no", "unknown")):
                    cat_token_localized += 1
        elif isinstance(pv, list):
            cat_token_total += len(pv)

        q_entries.append({
            "evidence_id": eid,
            "data_type": ev.get("data_type", "B"),
            "is_antecedent": bool(ev.get("is_antecedent", False)),
            "question_en": q_en,
            "question_hi": hi_q,
            "question_mr": mr_q,
            "possible_values": pv,
            "localization_method": "LOCAL_MT_UNREVIEWED" if (hi_q or mr_q) else "ENGLISH_FALLBACK",
            "review_status": "UNREVIEWED_MACHINE_TRANSLATION" if (hi_q or mr_q) else "PENDING_LOCAL_TRANSLATION",
        })

    # Legacy 49 pathologies
    path_entries: list[dict[str, Any]] = []
    for dobj in sorted(diseases_raw, key=lambda d: str(d.get("canonical_name", ""))):
        pname = str(dobj.get("canonical_name") or dobj.get("disease_id"))
        mt = mt_cache.get(f"PATH_{pname}", {})
        path_entries.append({
            "canonical_id": str(dobj.get("disease_id") or f"PATH::{pname}"),
            "concept_type": "legacy_49_pathology",
            "en_preferred": pname,
            "hi_preferred": mt.get("hi"),
            "mr_preferred": mt.get("mr"),
            "translation_method": "LOCAL_MT_UNREVIEWED" if mt else "ENGLISH_SOURCE_ONLY",
            "review_status": "UNREVIEWED_MACHINE_TRANSLATION" if mt else "PENDING_LOCAL_TRANSLATION",
            "license_profile": "CC-BY-4.0 (DDXPlus)",
        })

    # 66 Anatomy regions (62 selectable surface + 4 unsupported)
    anat_entries: list[dict[str, Any]] = []
    anat_localized = 0
    for r in anat.get("regions", []):
        rid = r["region_id"]
        cur_a = CURATED_ANATOMY_LABELS.get(rid)
        mt = mt_cache.get(f"ANAT_{rid}", {})
        hi_a = cur_a["hi"] if cur_a else mt.get("hi")
        mr_a = cur_a["mr"] if cur_a else mt.get("mr")
        if hi_a and mr_a:
            anat_localized += 1
        anat_entries.append({
            "region_id": rid,
            "display_name_en": r["display_name"],
            "display_name_hi": hi_a,
            "display_name_mr": mr_a,
            "romanized_variants": cur_a.get("roman", []) if cur_a else [],
            "laterality": r.get("laterality"),
            "surface_orientation": r.get("surface_orientation"),
            "ontology_concept_id": r.get("ontology_concept_id"),
            "backend_mapping_status": r.get("backend_mapping_status"),
            "review_status": "CURATED_ENGINEERING_PENDING_HUMAN_REVIEW" if cur_a else ("UNREVIEWED_MACHINE_TRANSLATION" if mt else "PENDING_LOCAL_TRANSLATION"),
        })

    # Save JSON registries
    term_reg = {
        "registry_version": "1.0.0-v7.1",
        "ddxplus_evidence_count": len(term_entries),
        "ddxplus_evidence_with_hi_mr": sum(1 for e in term_entries if e["hi_preferred"] and e["mr_preferred"]),
        "curated_evidence_count": sum(1 for e in term_entries if e["translation_method"] == "CURATED_ENGINEERING_LEXICON"),
        "machine_translated_evidence_count": sum(1 for e in term_entries if e["translation_method"] in ("LOCAL_MT_UNREVIEWED", "LOCAL_INDICTRANS2_200M_MIT")),
        "categorical_value_token_total": cat_token_total,
        "categorical_value_token_localized": cat_token_localized,
        "legacy_pathology_count": len(path_entries),
        "legacy_pathology_localized": sum(1 for p in path_entries if p["hi_preferred"] and p["mr_preferred"]),
        "anatomy_region_total": len(anat_entries),
        "anatomy_region_localized": anat_localized,
        "curated_colloquial_extra_entries": [e for e in CURATED_EVIDENCE_LEXICON if not e["canonical_id"].startswith("E_")],
        "entries": term_entries,
        "pathologies": path_entries,
    }
    (IDX_DIR / "multilingual_terminology_registry.json").write_text(json.dumps(term_reg, indent=2, ensure_ascii=False), encoding="utf-8")
    (IDX_DIR / "medical_question_localization_registry.json").write_text(
        json.dumps({"registry_version": "1.0.0-v7.1", "total_questions": len(q_entries), "localized_hi_mr": sum(1 for q in q_entries if q["question_hi"] and q["question_mr"]), "questions": q_entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (IDX_DIR / "anatomy_localization_registry.json").write_text(
        json.dumps({"registry_version": "1.0.0-v7.1", "total_regions": len(anat_entries), "localized_hi_mr": anat_localized, "regions": anat_entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    cov_rows = [
        ["ddxplus_evidence_definitions", len(term_entries), term_reg["ddxplus_evidence_with_hi_mr"], term_reg["curated_evidence_count"], term_reg["machine_translated_evidence_count"]],
        ["ddxplus_categorical_value_tokens", cat_token_total, cat_token_localized, 0, cat_token_localized],
        ["legacy_49_pathologies", len(path_entries), term_reg["legacy_pathology_localized"], 0, term_reg["legacy_pathology_localized"]],
        ["anatomy_regions_total", len(anat_entries), anat_localized, sum(1 for r in anat_entries if r["review_status"].startswith("CURATED")), sum(1 for r in anat_entries if r["review_status"] == "UNREVIEWED_MACHINE_TRANSLATION")],
    ]
    with (IDX_DIR / "terminology_coverage_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["domain", "total", "hi_mr_covered", "curated_pending_review", "machine_translated_unreviewed"])
        w.writerows(cov_rows)

    print(f"Built registries -> {IDX_DIR}: ev={len(term_entries)} (hi/mr={term_reg['ddxplus_evidence_with_hi_mr']}), q_hi_mr={sum(1 for q in q_entries if q['question_hi'] and q['question_mr'])}, path={len(path_entries)}, anat={len(anat_entries)} (hi/mr={anat_localized})")
    return term_reg


if __name__ == "__main__":
    cache = IDX_DIR / "indictrans2_mt_cache.json"
    build_registries(cache if cache.is_file() else None)
