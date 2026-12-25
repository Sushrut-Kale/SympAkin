"""Stages 5 & 12: Canonical Disease Registry & Clinical Concept Classification (Sections 11 & 12)."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb
from ml.knowledge_engineering.license_policy import combine_license_profiles

TARGET_ELIGIBLE_CLASSES = frozenset({"DISTINCT_DISEASE", "DISEASE_SUBTYPE", "SYNDROME"})

FAMILY_RE = re.compile(r"\b(?:disorder|disease of|diseases of|group|unspecified|not elsewhere classified|neoplasms?$|infections?$|disorders?$)\b", re.IGNORECASE)
SUBTYPE_RE = re.compile(r"\b(?:type\s+[12]|type\s+[ivx]+|subtype|variant|juvenile|congenital|acute|chronic|bacterial|viral|fungal|autosomal|hereditary|secondary|stage\s+[ivx\d]+)\b", re.IGNORECASE)
SYNDROME_RE = re.compile(r"\bsyndrome\b", re.IGNORECASE)
INJURY_RE = re.compile(r"\b(?:injur(?:y|ies)|fracture|burn|laceration|wound|poisoning|sprain|dislocation|trauma|bite|sting)\b", re.IGNORECASE)
COMPLICATION_RE = re.compile(r"\b(?:complication|postprocedural|sequela|adverse effect|toxicity)\b", re.IGNORECASE)
SYMPTOM_RE = re.compile(r"\b(?:headache|wheezing|cough|fever|nausea|vomiting|diarrhea|dizziness|fatigue|pain|rash|elevated blood pressure|pruritus|dyspnea|shortness of breath)\b", re.IGNORECASE)
HIST_RE = re.compile(r"^(?:fh\b|ph\b|history of\b|personal history|family history)", re.IGNORECASE)
PROC_RE = re.compile(r"\b(?:surgery|procedure|biopsy|screening|vaccination|examination|counseling|encounter for|therapy|rehabilitation)\b", re.IGNORECASE)
RISK_RE = re.compile(r"\b(?:exposure to|smoking|tobacco|alcohol use|obesity risk|consumed\b|contact with|sedentary)\b", re.IGNORECASE)

# Explicit high-risk distinction guards (Section 12)
EXACT_CONCEPT_OVERRIDES: dict[str, str] = {
    "headache": "SYMPTOM",
    "wheezing": "SYMPTOM",
    "elevated blood pressure": "CLINICAL_FINDING",
    "diabetes mellitus": "DISEASE_FAMILY",
    "diabetes": "DISEASE_FAMILY",
    "type 1 diabetes mellitus": "DISEASE_SUBTYPE",
    "type 1 diabetes": "DISEASE_SUBTYPE",
    "type 2 diabetes mellitus": "DISEASE_SUBTYPE",
    "type 2 diabetes": "DISEASE_SUBTYPE",
    "pneumonia": "DISTINCT_DISEASE",
    "bacterial pneumonia": "DISEASE_SUBTYPE",
    "migraine": "DISTINCT_DISEASE",
    "asthma": "DISTINCT_DISEASE",
    "hypertension": "DISTINCT_DISEASE",
    "essential hypertension": "DISEASE_SUBTYPE",
    "viral infection": "DISEASE_FAMILY",
    "disease": "NON_DISEASE_CONCEPT",
}


def norm_orpha(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() == "none":
        return None
    if s.upper().startswith("ORPHA:"):
        return s.upper()
    if s.isdigit():
        return f"ORPHA:{s}"
    return s


def norm_icd10_key(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip().upper().replace("ICD10CM:", "").replace("ICD10:", "").replace(".", "")
    if not s or s in ("NONE", "NAN", "NULL"):
        return None
    if re.match(r"^[A-Z]\d{2}[A-Z0-9]*$", s):
        return f"ICD10:{s}"
    return None


def norm_pref_id(val: Any, prefix: str) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("none", "nan", "null"):
        return None
    if not s.upper().startswith(prefix.upper()):
        return f"{prefix}{s}"
    return s


def _nz(val: Any) -> str | None:
    if val is None or pd.isna(val):
        return None
    s = str(val).strip()
    return s if s and s.lower() not in ("none", "nan", "null") else None


def classify_disease_concept(name: str, source_cat: str | None, icd10: str | None, mesh_tree: str | None, orpha: str | None, is_ddx_baseline: bool = False) -> str:
    """Classify a concept row into distinct disease vs family/subtype/syndrome/finding/symptom/non-disease (Section 12)."""
    if is_ddx_baseline:
        return "SYNDROME" if SYNDROME_RE.search(name or "") else ("DISEASE_SUBTYPE" if SUBTYPE_RE.search(name or "") else "DISTINCT_DISEASE")
    low = re.sub(r"\s+", " ", (name or "").strip().lower())
    if low in EXACT_CONCEPT_OVERRIDES:
        return EXACT_CONCEPT_OVERRIDES[low]
    cat_low = str(source_cat or "").strip().lower()
    if cat_low in ("medical_history", "past_medical_history"):
        return "RISK_FACTOR" if RISK_RE.search(low) else "HISTORICAL_CONDITION"
    if cat_low in ("event", "observation", "finding"):
        return "NON_DISEASE_CONCEPT" if RISK_RE.search(low) else "CLINICAL_FINDING"
    if HIST_RE.search(low):
        return "HISTORICAL_CONDITION"
    if RISK_RE.search(low):
        return "RISK_FACTOR"
    if PROC_RE.search(low):
        return "PROCEDURE"

    icd_bare = (icd10 or "").replace("ICD10:", "")
    if icd_bare:
        ch = icd_bare[0]
        if ch == "R":
            return "SYMPTOM" if SYMPTOM_RE.search(low) else "CLINICAL_FINDING"
        if ch in ("S", "T") and (icd_bare < "T80" or "injur" in low or "fractur" in low or "burn" in low):
            return "INJURY"
        if ch in ("V", "W", "X", "Y", "Z"):
            return "NON_DISEASE_CONCEPT"

    if mesh_tree and str(mesh_tree).startswith("C26"):
        return "INJURY"
    if INJURY_RE.search(low):
        return "INJURY"
    if COMPLICATION_RE.search(low):
        return "COMPLICATION"
    if low in ("headache", "wheezing", "fever", "cough", "nausea", "vomiting", "diarrhea", "dizziness"):
        return "SYMPTOM"
    if SYNDROME_RE.search(low):
        return "SYNDROME"
    if SUBTYPE_RE.search(low):
        return "DISEASE_SUBTYPE"
    if FAMILY_RE.search(low):
        return "DISEASE_FAMILY"
    return "DISTINCT_DISEASE"


def assign_clinical_category(name: str, icd10: str | None, has_orpha: bool) -> str:
    """Assign high-level clinical category cleanly without claiming uniform coverage (Section 30)."""
    icd_bare = (icd10 or "").replace("ICD10:", "")
    low = (name or "").lower()
    if icd_bare:
        c = icd_bare[0]
        if c == "J":
            return "Respiratory"
        if c == "I":
            return "Cardiovascular"
        if c == "K":
            return "Gastrointestinal"
        if c == "G":
            return "Neurological"
        if c == "E":
            return "Endocrine and metabolic"
        if c in ("A", "B"):
            return "Infectious"
        if c == "M":
            return "Musculoskeletal"
        if c == "L":
            return "Dermatological"
        if c == "N":
            return "Renal and urinary" if icd_bare[:3] <= "N39" else "Reproductive health"
        if c == "D" and icd_bare[:3] >= "D50":
            return "Hematological" if icd_bare[:3] <= "D77" else "Immune and inflammatory"
        if c == "H":
            return "Ophthalmological" if icd_bare[:3] <= "H59" else "Ear, nose and throat"
        if c == "O":
            return "Reproductive health"
        if c == "F":
            return "Mental health"
        if c == "P":
            return "Pediatric conditions"
        if c == "Q":
            return "Rare diseases"
    if any(k in low for k in ("pneumonia", "asthma", "bronch", "copd", "respiratory", "lung", "pulmonary", "pleur", "rhinitis")):
        return "Respiratory"
    if any(k in low for k in ("heart", "cardiac", "coronary", "hypertension", "arrhythmia", "atrial", "myocard", "pericard", "vascular", "thromb")):
        return "Cardiovascular"
    if any(k in low for k in ("gastr", "hepat", "liver", "colitis", "pancrea", "appendic", "esophag", "crohn", "bowel", "ulcer")):
        return "Gastrointestinal"
    if any(k in low for k in ("migraine", "epilep", "stroke", "neuro", "parkinson", "alzheimer", "encephal", "myasthen", "ataxia", "sclerosis")):
        return "Neurological"
    if any(k in low for k in ("diabet", "thyroid", "metabolic", "adrenal", "pituitary", "hyperchol", "obesity")):
        return "Endocrine and metabolic"
    if any(k in low for k in ("infect", "sepsis", "tuberculosis", "influenza", "covid", "hiv", "malaria", "hepatitis", "viral", "bacterial")):
        return "Infectious"
    if any(k in low for k in ("arthrit", "osteop", "spondyl", "myopath", "muscul", "scoliosis")):
        return "Musculoskeletal"
    if any(k in low for k in ("dermat", "psoriasis", "eczema", "urticaria", "skin", "melanoma", "pemphigus", "vitiligo")):
        return "Dermatological"
    if any(k in low for k in ("renal", "kidney", "nephr", "cystitis", "urinary", "glomerul")):
        return "Renal and urinary"
    if any(k in low for k in ("anemia", "leukemia", "hemophil", "thrombocytop", "lymphoma", "myeloma")):
        return "Hematological"
    if any(k in low for k in ("lupus", "autoimmune", "immunodef", "allergy", "anaphylax", "vasculitis")):
        return "Immune and inflammatory"
    if any(k in low for k in ("otitis", "sinusitis", "pharyng", "tonsill", "laryng", "hearing", "deafness", "tinnitus")):
        return "Ear, nose and throat"
    if any(k in low for k in ("glaucoma", "cataract", "retin", "macular", "conjunctiv", "uveit", "corneal")):
        return "Ophthalmological"
    if any(k in low for k in ("pregnan", "ovarian", "endometri", "prostate", "uter", "testicular", "erectile")):
        return "Reproductive health"
    if any(k in low for k in ("depress", "anxiety", "schizo", "bipolar", "autism", "adhd", "psych")):
        return "Mental health"
    if any(k in low for k in ("neonatal", "pediatric", "childhood", "infantile", "congenital")):
        return "Pediatric conditions"
    if has_orpha:
        return "Rare diseases"
    return "Other / Unclassified"


def build_canonical_disease_registry(
    out_dir: Path,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Canonicalize diseases across unrestricted + research_only using strict ontology-ID anchoring."""
    mdr = ROOT / "medical_data_repository"
    ddx_meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    ddx_ids = {d["disease_id"] if isinstance(d, dict) else str(d) for d in ddx_meta.get("diseases", [])}

    con = connect_bounded_duckdb(cfg)
    raw_frames: list[pd.DataFrame] = []
    for tier in ("unrestricted", "research_only"):
        p = (mdr / "05_integrated" / tier / "diseases.parquet").as_posix()
        df = con.execute(f"""
            SELECT disease_id, canonical_name, original_name, synonyms, disease_category,
                   ICD10_code, ICD11_code, SNOMED_CT_code, UMLS_CUI, MONDO_id, DOID, ORPHA_code,
                   source_dataset_id, source_record_id, mapping_confidence, mapping_method, validation_status
            FROM read_parquet('{p}')
        """).fetch_df()
        df["tier"] = tier
        raw_frames.append(df)

    # Quarantine summary count only (never merged into unrestricted/research_only canonical table)
    qp = (mdr / "05_integrated" / "unverified_quarantine" / "diseases.parquet").as_posix()
    q_count = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{qp}')").fetchone()[0])
    con.close()

    all_raw = pd.concat(raw_frames, ignore_index=True)

    # Build deterministic union-key anchored STRICTLY on exact verified ontology IDs (never fuzzy names!)
    # Priority key selection prevents false merging when multiple codes are missing
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    name_to_anchors: dict[str, set[str]] = defaultdict(set)
    source_id_to_canonical: dict[str, str] = {}

    for rec in all_raw.to_dict("records"):
        did = str(rec["disease_id"] or "").strip()
        mondo = norm_pref_id(_nz(rec.get("MONDO_id")) or (did if did.startswith("MONDO:") else None), "MONDO:")
        orpha = norm_orpha(_nz(rec.get("ORPHA_code")) or (did if did.startswith("ORPHA:") else None))
        doid = norm_pref_id(_nz(rec.get("DOID")) or (did if did.startswith("DOID:") else None), "DOID:")
        umls = norm_pref_id(_nz(rec.get("UMLS_CUI")), "UMLS:")
        icd = norm_icd10_key(_nz(rec.get("ICD10_code")) or (did if did.startswith(("ICD10:", "ICD10CM:")) else None))
        mesh = did if did.startswith("MESH:") else None

        if mondo:
            anchor = mondo
            method = "EXACT_MONDO_ID"
        elif orpha:
            anchor = orpha
            method = "EXACT_ORPHA_ID"
        elif doid:
            anchor = doid
            method = "EXACT_DOID"
        elif icd:
            anchor = icd
            method = "EXACT_ICD10"
        elif umls:
            anchor = umls
            method = "EXACT_UMLS_CUI"
        elif mesh:
            anchor = mesh
            method = "EXACT_MESH_ID"
        else:
            anchor = f"SRC:{did}"
            method = "SOURCE_SPECIFIC_ID"

        rec["_mondo"] = mondo
        rec["_orpha"] = orpha
        rec["_doid"] = doid
        rec["_umls"] = umls
        rec["_icd10"] = icd
        rec["_mesh"] = mesh
        rec["_anchor"] = anchor
        rec["_method"] = method
        groups[anchor].append(rec)
        nm_key = re.sub(r"\s+", " ", str(rec.get("canonical_name") or "").strip().lower())
        if nm_key and len(nm_key) >= 3:
            name_to_anchors[nm_key].add(anchor)

    # Detect exact-name collisions across distinct ontology anchors for human review (never merge automatically!)
    ambig_queue_rows: list[dict[str, Any]] = []
    for nm, anchors in name_to_anchors.items():
        if len(anchors) > 1:
            sorted_a = sorted(anchors)
            ambig_queue_rows.append({
                "review_id": f"REV_DIS_{hashlib.sha1(nm.encode()).hexdigest()[:12]}",
                "entity_type": "DISEASE",
                "original_source": "MULTI_SOURCE_REGISTRY",
                "original_concept": nm,
                "candidate_mapping": "|".join(sorted_a[:6]),
                "supporting_evidence": f"{len(sorted_a)} distinct ontology anchors share normalized name '{nm}'",
                "reason_for_ambiguity": "SAME_SURFACE_NAME_DIFFERENT_ONTOLOGY_ANCHORS",
                "proposed_action": "CONFIRM_EQUIVALENT_OR_KEEP_SEPARATE",
                "reviewer_status": "PENDING_HUMAN_REVIEW",
                "reviewer_decision": None,
                "review_timestamp": None,
            })

    # Materialize canonical disease rows + source_id crosswalk lookup
    canon_rows: list[dict[str, Any]] = []
    source_id_rows: list[dict[str, Any]] = []
    for anchor, recs in sorted(groups.items()):
        cid = f"CANDIS_{hashlib.sha1(anchor.encode()).hexdigest()[:14]}"
        # Prefer unrestricted authoritative label (ddxplus > mondo > disease_ontology > orphadata > mesh > icd10)
        prio = {"ddxplus": 0, "mondo": 1, "disease_ontology": 2, "orphadata_phenotypes": 3, "mesh": 4, "medlineplus_genetics": 5, "ordo": 6, "hpo_phenotype_hpoa": 7, "icd10": 8}
        recs_sorted = sorted(recs, key=lambda r: (0 if r["tier"] == "unrestricted" else 1, prio.get(str(r["source_dataset_id"]), 99)))
        primary = recs_sorted[0]
        pref_name = str(primary.get("canonical_name") or primary.get("original_name") or anchor).strip()

        syns: set[str] = set()
        unres_syns: set[str] = set()
        ext_mondo, ext_doid, ext_orpha, ext_umls, ext_icd10, ext_snomed, ext_mesh, ddx_refs, srcs, tiers = set(), set(), set(), set(), set(), set(), set(), set(), set(), set()
        mesh_tree = None
        for r in recs:
            did = str(r["disease_id"] or "")
            source_id_to_canonical[did] = cid
            source_id_rows.append({"raw_disease_id": did, "canonical_disease_id": cid, "source_dataset_id": str(r["source_dataset_id"]), "license_profile": r["tier"]})
            if r.get("canonical_name"):
                syns.add(str(r["canonical_name"]).strip())
                if r["tier"] == "unrestricted":
                    unres_syns.add(str(r["canonical_name"]).strip())
            if r.get("original_name"):
                syns.add(str(r["original_name"]).strip())
                if r["tier"] == "unrestricted":
                    unres_syns.add(str(r["original_name"]).strip())
            if r["_mondo"]:
                ext_mondo.add(r["_mondo"])
            if r["_doid"]:
                ext_doid.add(r["_doid"])
            if r["_orpha"]:
                ext_orpha.add(r["_orpha"])
            if r["_umls"]:
                ext_umls.add(r["_umls"])
            if r["_icd10"]:
                ext_icd10.add(r["_icd10"])
            if r["_mesh"]:
                ext_mesh.add(r["_mesh"])
            if r.get("SNOMED_CT_code") and not pd.isna(r.get("SNOMED_CT_code")):
                ext_snomed.add(str(r["SNOMED_CT_code"]))
            if did in ddx_ids or str(r["source_dataset_id"]) == "ddxplus":
                ddx_refs.add(did)
            if str(r["source_dataset_id"]) == "mesh" and r.get("disease_category"):
                mesh_tree = str(r["disease_category"])
            srcs.add(str(r["source_dataset_id"]))
            tiers.add(r["tier"])

        syns.discard(pref_name)
        unres_syns.discard(pref_name)
        is_ddx = any(str(r["source_dataset_id"]) == "ddxplus" for r in recs)
        # Catalog availability is unrestricted if published by any unrestricted source; per-edge license remains strict on relationships/crosswalks
        lic = "unrestricted" if "unrestricted" in tiers else combine_license_profiles(tiers)
        cclass = classify_disease_concept(pref_name, primary.get("disease_category"), next(iter(ext_icd10), None), mesh_tree, next(iter(ext_orpha), None), is_ddx_baseline=is_ddx)
        is_target = cclass in TARGET_ELIGIBLE_CLASSES
        clin_cat = assign_clinical_category(pref_name, next(iter(ext_icd10), None), bool(ext_orpha))
        has_std_code = bool(ext_mondo or ext_doid or ext_orpha or ext_umls or ext_icd10 or ext_mesh or ext_snomed)

        canon_rows.append({
            "canonical_disease_id": cid,
            "anchor_key": anchor,
            "preferred_name": pref_name,
            "synonyms_json": json.dumps(sorted(list(unres_syns if lic == "unrestricted" else syns))[:25]),
            "mondo_ids": "|".join(sorted(ext_mondo)) or None,
            "doid_ids": "|".join(sorted(ext_doid)) or None,
            "orpha_ids": "|".join(sorted(ext_orpha)) or None,
            "umls_cuis": "|".join(sorted(ext_umls)) or None,
            "icd10_codes": "|".join(sorted(ext_icd10)) or None,
            "snomed_ct_codes": "|".join(sorted(ext_snomed)) or None,
            "mesh_ids": "|".join(sorted(ext_mesh)) or None,
            "ddxplus_disease_ids": "|".join(sorted(ddx_refs)) or None,
            "is_ddxplus_baseline": is_ddx,
            "ontology_source": str(primary["source_dataset_id"]),
            "clinical_category": clin_cat,
            "disease_concept_class": cclass,
            "is_valid_disease_target": is_target,
            "mapping_confidence": 1.0 if has_std_code else 0.70,
            "mapping_status": "VERIFIED_ONTOLOGY_ANCHOR" if has_std_code else "SOURCE_SPECIFIC_ONLY",
            "mapping_method": primary["_method"],
            "source_provenance": "|".join(sorted(srcs)),
            "source_count": len(srcs),
            "license_profile": lic,
            "clinical_concept_status": "TARGET_ELIGIBLE_CONCEPT" if is_target else f"EXCLUDED_{cclass}",
            "reasoning_eligibility_status": "PENDING_EVIDENCE_QUALIFICATION" if is_target else "EXCLUDED_NON_DISEASE_TARGET",
        })

    canon_df = pd.DataFrame(canon_rows)
    pq.write_table(pa.Table.from_pandas(canon_df, preserve_index=False), out_dir / "canonical_diseases" / "canonical_disease_registry.parquet")
    # Also write strictly unrestricted subset
    unres_df = canon_df[canon_df["license_profile"] == "unrestricted"]
    (out_dir / "canonical_diseases" / "unrestricted").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(unres_df, preserve_index=False), out_dir / "canonical_diseases" / "unrestricted" / "canonical_disease_registry.parquet")

    # Save raw->canonical ID bridge for fast downstream DuckDB joins
    id_map_df = pd.DataFrame(source_id_rows).drop_duplicates(subset=["raw_disease_id", "license_profile"])
    pq.write_table(pa.Table.from_pandas(id_map_df, preserve_index=False), out_dir / "canonical_diseases" / "raw_to_canonical_disease_map.parquet")

    amb_df = pd.DataFrame(ambig_queue_rows) if ambig_queue_rows else pd.DataFrame(columns=["review_id", "entity_type", "original_source", "original_concept", "candidate_mapping", "supporting_evidence", "reason_for_ambiguity", "proposed_action", "reviewer_status", "reviewer_decision", "review_timestamp"])
    pq.write_table(pa.Table.from_pandas(amb_df, preserve_index=False), out_dir / "review_queues" / "ambiguous_disease_review_queue.parquet")

    return {
        "raw_rows_unrestricted_plus_research": len(all_raw),
        "quarantined_raw_disease_rows_excluded": q_count,
        "canonical_disease_entities_total": len(canon_df),
        "canonical_unrestricted_count": len(unres_df),
        "canonical_research_only_count": int((canon_df["license_profile"] == "research_only").sum()),
        "valid_disease_targets": int(canon_df["is_valid_disease_target"].sum()),
        "excluded_non_disease_concepts": int((~canon_df["is_valid_disease_target"]).sum()),
        "concept_class_breakdown": canon_df["disease_concept_class"].value_counts().to_dict(),
        "ddxplus_baseline_mapped": int(canon_df["is_ddxplus_baseline"].sum()),
        "ambiguous_disease_review_queue_count": len(amb_df),
        "clinical_category_counts": canon_df[canon_df["is_valid_disease_target"]]["clinical_category"].value_counts().to_dict(),
    }
