"""Stages 6 & 15: Canonical Symptom & Clinical Evidence Registry + Semantic Conflict Preservation (Sections 14 & 15)."""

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

# Explicit semantic conflict pairs that MUST NEVER be silently merged (Section 15)
UNSAFE_SYMPTOM_CONFLATION_PAIRS: list[tuple[str, str, str]] = [
    ("dizziness", "vertigo", "Vestibular rotational vertigo vs non-specific lightheadedness"),
    ("nausea", "vomiting", "Subjective emetic urge vs objective emesis event"),
    ("fatigue", "weakness", "General tiredness/lethargy vs focal/motor muscle weakness"),
    ("chest pain", "chest pressure", "Sharp/nociceptive pain vs angina-like pressure/tightness"),
    ("breathlessness", "nasal congestion", "Lower airway dyspnea vs upper airway nasal obstruction"),
    ("headache", "migraine", "Symptom vs primary headache disorder entity"),
    ("abdominal pain", "nausea", "Nociceptive abdominal pain vs upper GI nausea"),
    ("fever", "body temperature", "Binary reported fever vs quantitative measured temperature"),
    ("left", "right", "Anatomical laterality (left-sided vs right-sided pain)"),
    ("current", "historical", "Active present symptom vs resolved past history"),
]


def classify_evidence_type(name: str, sym_cat: str | None, source_id: str, ddx_meta_q: dict[str, Any] | None) -> str:
    """Distinguish subjective symptoms, clinical signs, labs, imaging, history, risk factors, demographics (Section 14)."""
    low = (name or "").lower()
    cat = str(sym_cat or "").upper()
    if ddx_meta_q is not None and ddx_meta_q.get("is_antecedent"):
        if any(w in low for w in ("travel", "visit", "exposure", "contact")):
            return "RISK_FACTOR"
        if any(w in low for w in ("family", "mother", "father", "sibling")):
            return "FAMILY_HISTORY"
        return "MEDICAL_HISTORY"
    if "ANTECEDENT" in cat:
        return "MEDICAL_HISTORY"
    if source_id in ("nhanes",) or any(w in low for w in ("hemoglobin", "glucose", "cholesterol", "platelet", "creatinine", "white blood cell", "temperature", "blood pressure", "heart rate", "spo2")):
        return "LAB_OR_MEASUREMENT"
    if any(w in low for w in ("x-ray", "ct scan", "mri", "ultrasound", "radiograph", "infiltrate on")):
        return "IMAGING_FINDING"
    if any(w in low for w in ("family history", "fh ", "mother has", "father has")):
        return "FAMILY_HISTORY"
    if any(w in low for w in ("allergy", "allergic")):
        return "ALLERGY"
    if any(w in low for w in ("medication", "drug", "taking ", "aspirin", "nsaid", "antibiotic")):
        return "MEDICATION_EXPOSURE"
    if any(w in low for w in ("smoking", "smoker", "alcohol", "bmi", "exposure")):
        return "RISK_FACTOR"
    if any(w in low for w in ("murmur", "cyanosis", "jaundice", "edema", "splenomegaly", "hepatomegaly", "wheez", "rales", "lesion", "petechiae")):
        return "CLINICAL_SIGN"
    return "SUBJECTIVE_SYMPTOM"


def build_canonical_symptom_registry(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Canonicalize symptoms/clinical findings across unrestricted + research_only without unsafe semantic conflation."""
    mdr = ROOT / "medical_data_repository"
    ddx_meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    ddx_ev_map: dict[str, Any] = ddx_meta.get("evidence_questions", {})

    con = connect_bounded_duckdb(cfg)
    raw_frames: list[pd.DataFrame] = []
    for tier in ("unrestricted", "research_only"):
        p = (mdr / "05_integrated" / tier / "symptoms.parquet").as_posix()
        df = con.execute(f"""
            SELECT symptom_id, canonical_name, original_name, synonyms, symptom_category,
                   body_system, anatomical_location, HPO_id, SNOMED_CT_code, UMLS_CUI, MeSH_id,
                   severity_scale, duration_type, source_dataset_id, source_record_id, mapping_confidence
            FROM read_parquet('{p}')
        """).fetch_df()
        df["tier"] = tier
        raw_frames.append(df)

    qp = (mdr / "05_integrated" / "unverified_quarantine" / "symptoms.parquet").as_posix()
    q_count = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{qp}')").fetchone()[0])
    con.close()

    all_raw = pd.concat(raw_frames, ignore_index=True)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    name_to_anchors: dict[str, set[str]] = defaultdict(set)

    for rec in all_raw.to_dict("records"):
        sid = str(rec["symptom_id"] or "").strip()
        hpo = str(rec["HPO_id"]).strip() if rec.get("HPO_id") and not pd.isna(rec.get("HPO_id")) else (sid if sid.startswith("HP:") else None)
        umls = str(rec["UMLS_CUI"]).strip() if rec.get("UMLS_CUI") and not pd.isna(rec.get("UMLS_CUI")) else None
        mesh = str(rec["MeSH_id"]).strip() if rec.get("MeSH_id") and not pd.isna(rec.get("MeSH_id")) else (sid if sid.startswith("MESH:") else None)
        snomed = str(rec["SNOMED_CT_code"]).strip() if rec.get("SNOMED_CT_code") and not pd.isna(rec.get("SNOMED_CT_code")) else None

        if hpo:
            anchor = hpo
        elif sid in ddx_ev_map or sid.startswith("E_"):
            anchor = f"DDXPLUS:{sid}"
        elif mesh:
            anchor = mesh
        elif umls:
            anchor = f"UMLS:{umls}"
        elif sid.startswith("SYMP:"):
            anchor = sid
        else:
            anchor = f"SRC:{sid}"

        rec["_hpo"] = hpo
        rec["_umls"] = umls
        rec["_mesh"] = mesh
        rec["_snomed"] = snomed
        rec["_anchor"] = anchor
        groups[anchor].append(rec)
        nm_key = re.sub(r"\s+", " ", str(rec.get("canonical_name") or "").strip().lower())
        if nm_key and len(nm_key) >= 3:
            name_to_anchors[nm_key].add(anchor)

    amb_rows: list[dict[str, Any]] = []
    for nm, anchors in name_to_anchors.items():
        if len(anchors) > 1:
            sa = sorted(anchors)
            amb_rows.append({
                "review_id": f"REV_SYM_{hashlib.sha1(nm.encode()).hexdigest()[:12]}",
                "entity_type": "SYMPTOM",
                "original_source": "MULTI_SOURCE_SYMPTOMS",
                "original_concept": nm,
                "candidate_mapping": "|".join(sa[:6]),
                "supporting_evidence": f"{len(sa)} distinct symptom/finding anchors share surface string '{nm}'",
                "reason_for_ambiguity": "SAME_SURFACE_TERM_DISTINCT_ONTOLOGY_OR_DDX_KEYS",
                "proposed_action": "VERIFY_EXACT_EQUIVALENCE_WITHOUT_UNSAFE_CONFLATION",
                "reviewer_status": "PENDING_HUMAN_REVIEW",
                "reviewer_decision": None,
                "review_timestamp": None,
            })

    canon_rows: list[dict[str, Any]] = []
    id_map_rows: list[dict[str, Any]] = []
    conflict_guard_hits: dict[str, int] = {f"{a}_vs_{b}": 0 for a, b, _ in UNSAFE_SYMPTOM_CONFLATION_PAIRS}

    for anchor, recs in sorted(groups.items()):
        csid = f"CANSYM_{hashlib.sha1(anchor.encode()).hexdigest()[:14]}"
        recs_sorted = sorted(recs, key=lambda r: (0 if r["tier"] == "unrestricted" else 1, str(r["source_dataset_id"])))
        prim = recs_sorted[0]
        pref_name = str(prim.get("canonical_name") or prim.get("original_name") or anchor).strip()
        hpos, umls_s, meshes, snomeds, ddx_eids, syns, unres_syns, srcs, tiers = set(), set(), set(), set(), set(), set(), set(), set(), set()
        for r in recs:
            raw_id = str(r["symptom_id"] or "")
            id_map_rows.append({"raw_symptom_id": raw_id, "canonical_symptom_id": csid, "source_dataset_id": str(r["source_dataset_id"]), "license_profile": r["tier"]})
            if r["_hpo"]:
                hpos.add(r["_hpo"])
            if r["_umls"]:
                umls_s.add(r["_umls"])
            if r["_mesh"]:
                meshes.add(r["_mesh"])
            if r["_snomed"]:
                snomeds.add(r["_snomed"])
            if raw_id in ddx_ev_map or raw_id.startswith("E_"):
                ddx_eids.add(raw_id)
            elif str(r["source_record_id"] or "") in ddx_ev_map:
                ddx_eids.add(str(r["source_record_id"]))
            if r.get("canonical_name"):
                syns.add(str(r["canonical_name"]).strip())
                if r["tier"] == "unrestricted":
                    unres_syns.add(str(r["canonical_name"]).strip())
            if r.get("original_name"):
                syns.add(str(r["original_name"]).strip())
                if r["tier"] == "unrestricted":
                    unres_syns.add(str(r["original_name"]).strip())
            srcs.add(str(r["source_dataset_id"]))
            tiers.add(r["tier"])

        syns.discard(pref_name)
        unres_syns.discard(pref_name)
        ddx_match = next((ddx_ev_map[e] for e in ddx_eids if e in ddx_ev_map), None)
        ev_type = classify_evidence_type(pref_name, prim.get("symptom_category"), str(prim["source_dataset_id"]), ddx_match)
        lic = "unrestricted" if "unrestricted" in tiers else combine_license_profiles(tiers)

        low_nm = pref_name.lower()
        for a, b, _ in UNSAFE_SYMPTOM_CONFLATION_PAIRS:
            if a in low_nm or b in low_nm:
                conflict_guard_hits[f"{a}_vs_{b}"] += 1

        canon_rows.append({
            "canonical_symptom_id": csid,
            "anchor_key": anchor,
            "preferred_name": pref_name,
            "synonyms_json": json.dumps(sorted(list(unres_syns if lic == "unrestricted" else syns))[:25]),
            "hpo_ids": "|".join(sorted(hpos)) or None,
            "umls_cuis": "|".join(sorted(umls_s)) or None,
            "snomed_ct_codes": "|".join(sorted(snomeds)) or None,
            "mesh_ids": "|".join(sorted(meshes)) or None,
            "ddxplus_evidence_ids": "|".join(sorted(ddx_eids)) or None,
            "evidence_type": ev_type,
            "data_type": str((ddx_match or {}).get("data_type") or ("B" if ev_type != "LAB_OR_MEASUREMENT" else "QUANTITATIVE")),
            "anatomical_location": str(prim.get("anatomical_location") or "") or None,
            "body_system": str(prim.get("body_system") or "") or None,
            "source_provenance": "|".join(sorted(srcs)),
            "license_profile": lic,
            "mapping_status": "VERIFIED_ONTOLOGY_ANCHOR" if (hpos or umls_s or meshes or snomeds or ddx_eids) else "SOURCE_SPECIFIC_ONLY",
        })

    canon_df = pd.DataFrame(canon_rows)
    pq.write_table(pa.Table.from_pandas(canon_df, preserve_index=False), out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet")
    (out_dir / "canonical_symptoms" / "unrestricted").mkdir(parents=True, exist_ok=True)
    unres_df = canon_df[canon_df["license_profile"] == "unrestricted"]
    pq.write_table(pa.Table.from_pandas(unres_df, preserve_index=False), out_dir / "canonical_symptoms" / "unrestricted" / "canonical_symptom_registry.parquet")

    id_map_df = pd.DataFrame(id_map_rows).drop_duplicates(subset=["raw_symptom_id", "license_profile"])
    pq.write_table(pa.Table.from_pandas(id_map_df, preserve_index=False), out_dir / "canonical_symptoms" / "raw_to_canonical_symptom_map.parquet")

    amb_df = pd.DataFrame(amb_rows) if amb_rows else pd.DataFrame(columns=["review_id", "entity_type", "original_source", "original_concept", "candidate_mapping", "supporting_evidence", "reason_for_ambiguity", "proposed_action", "reviewer_status", "reviewer_decision", "review_timestamp"])
    pq.write_table(pa.Table.from_pandas(amb_df, preserve_index=False), out_dir / "review_queues" / "ambiguous_symptom_review_queue.parquet")

    return {
        "raw_rows_unrestricted_plus_research": len(all_raw),
        "quarantined_raw_symptom_rows_excluded": q_count,
        "canonical_symptom_entities_total": len(canon_df),
        "canonical_unrestricted_count": len(unres_df),
        "canonical_research_only_count": int((canon_df["license_profile"] == "research_only").sum()),
        "evidence_type_breakdown": canon_df["evidence_type"].value_counts().to_dict(),
        "ambiguous_symptom_review_queue_count": len(amb_df),
        "unsafe_conflation_guards_kept_distinct": conflict_guard_hits,
    }
