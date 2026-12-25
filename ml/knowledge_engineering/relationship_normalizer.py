"""Stages 8, 12, 16, 17, 18, 28: Disease-Symptom Relationship Normalization, Semantics & Conflict Detection."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb
from ml.knowledge_engineering.license_policy import combine_license_profiles
from ml.knowledge_engineering.source_lineage import get_lineage_info

# Canonical Section 17 Relationship Semantics
VALID_RELATIONSHIP_TYPES = frozenset({
    "HAS_SYMPTOM",
    "HAS_CLINICAL_SIGN",
    "ASSOCIATED_WITH",
    "HAS_RISK_FACTOR",
    "HAS_COMPLICATION",
    "HAS_LAB_FINDING",
    "HAS_IMAGING_FINDING",
    "MAY_PRESENT_WITH",
    "TYPICALLY_ABSENT",
    "EXPLICITLY_EXCLUDED",
    "DIFFERENTIAL_RELATION",
    "ONTOLOGY_PARENT",
    "ONTOLOGY_CHILD",
    "EQUIVALENT_CONCEPT",
})


def _map_origin(source_id: str, ev_type: str | None) -> str:
    s = str(source_id or "").lower()
    e = str(ev_type or "").upper()
    if s in ("ddxplus", "open_xddx"):
        return "SYNTHETIC_PATIENT_OBSERVATION"
    if s in ("orphadata_phenotypes", "hoom", "hpo_phenotype_hpoa"):
        return "PUBLISHED_STATISTICAL_ESTIMATE"
    if s in ("bodhi_s", "bodhi_m"):
        return "CURATED_CLINICAL_ASSOCIATION"
    if s in ("primekg", "monarch_initiative", "hetionet", "ctd"):
        return "KNOWLEDGE_GRAPH_ASSOCIATION"
    if s in ("hsdn",):
        return "LITERATURE_EXTRACTED_RELATIONSHIP"
    if s in ("bangla_disease_symptom",):
        return "WEAKLY_EXTRACTED_RELATIONSHIP"
    if "SYNTH" in e:
        return "SYNTHETIC_PATIENT_OBSERVATION"
    if "LITERATURE" in e:
        return "LITERATURE_EXTRACTED_RELATIONSHIP"
    if "CLINICIAN" in e:
        return "CURATED_CLINICAL_ASSOCIATION"
    if "DERIVED" in e:
        return "KNOWLEDGE_GRAPH_ASSOCIATION"
    return "UNKNOWN_ORIGIN"


def _map_relation_type(raw_rel: str | None, polarity: str, origin: str, sym_ev_type: str | None, freq_cat: str | None) -> str:
    r = str(raw_rel or "").upper()
    if polarity == "ABSENT" or "EXCLUD" in r or "ABSENT" in r:
        return "EXPLICITLY_EXCLUDED"
    if "ANTECEDENT" in r:
        return "HAS_RISK_FACTOR"
    if origin in ("KNOWLEDGE_GRAPH_ASSOCIATION", "LITERATURE_EXTRACTED_RELATIONSHIP", "WEAKLY_EXTRACTED_RELATIONSHIP"):
        return "ASSOCIATED_WITH"
    st = str(sym_ev_type or "").upper()
    if st == "CLINICAL_SIGN":
        return "HAS_CLINICAL_SIGN"
    if st == "RISK_FACTOR":
        return "HAS_RISK_FACTOR"
    if st == "LAB_OR_MEASUREMENT":
        return "HAS_LAB_FINDING"
    if st == "IMAGING_FINDING":
        return "HAS_IMAGING_FINDING"
    fc = str(freq_cat or "").lower()
    if "occasional" in fc or "rare" in fc or origin == "SYNTHETIC_PATIENT_OBSERVATION":
        return "MAY_PRESENT_WITH"
    return "HAS_SYMPTOM"


def normalize_relationships(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Normalize disease-symptom relations across unrestricted & research_only; isolate quarantine separately."""
    mdr = ROOT / "medical_data_repository"
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet", columns=["canonical_disease_id", "anchor_key", "is_valid_disease_target", "license_profile"])
    dis_raw_map = pd.read_parquet(out_dir / "canonical_diseases" / "raw_to_canonical_disease_map.parquet")
    dis_cw = pd.read_parquet(out_dir / "crosswalks" / "disease_ontology_crosswalk.parquet", columns=["canonical_disease_id", "external_code", "license_profile"])

    can_sym = pd.read_parquet(out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet", columns=["canonical_symptom_id", "anchor_key", "evidence_type", "license_profile"])
    sym_raw_map = pd.read_parquet(out_dir / "canonical_symptoms" / "raw_to_canonical_symptom_map.parquet")
    sym_cw = pd.read_parquet(out_dir / "crosswalks" / "symptom_ontology_crosswalk.parquet", columns=["canonical_symptom_id", "external_code", "license_profile"])

    # Build fast in-memory resolver dicts prioritizing unrestricted IDs cleanly
    dis_lic_map = dict(zip(can_dis["canonical_disease_id"], can_dis["license_profile"]))
    dis_valid_map = dict(zip(can_dis["canonical_disease_id"], can_dis["is_valid_disease_target"]))
    sym_lic_map = dict(zip(can_sym["canonical_symptom_id"], can_sym["license_profile"]))
    sym_type_map = dict(zip(can_sym["canonical_symptom_id"], can_sym["evidence_type"]))

    dis_lookup: dict[str, str] = {}
    for df_m, kcol in ((dis_raw_map.sort_values("license_profile", ascending=False), "raw_disease_id"), (dis_cw.sort_values("license_profile", ascending=False), "external_code")):
        for k, v in zip(df_m[kcol], df_m["canonical_disease_id"]):
            if k:
                sk = str(k).strip()
                if sk not in dis_lookup or dis_lic_map.get(v) == "unrestricted":
                    dis_lookup[sk] = str(v)

    sym_lookup: dict[str, str] = {}
    for df_m, kcol in ((sym_raw_map.sort_values("license_profile", ascending=False), "raw_symptom_id"), (sym_cw.sort_values("license_profile", ascending=False), "external_code")):
        for k, v in zip(df_m[kcol], df_m["canonical_symptom_id"]):
            if k:
                sk = str(k).strip()
                if sk not in sym_lookup or sym_lic_map.get(v) == "unrestricted":
                    sym_lookup[sk] = str(v)

    con = connect_bounded_duckdb(cfg)
    # Quarantine export tracked strictly in quarantine/ folder ONLY
    qp = (mdr / "05_integrated" / "unverified_quarantine" / "disease_symptom_relations.parquet").as_posix()
    q_df = con.execute(f"SELECT *, 'unverified_quarantine' AS license_profile FROM read_parquet('{qp}')").fetch_df()
    pq.write_table(pa.Table.from_pandas(q_df, preserve_index=False), out_dir / "quarantine" / "quarantined_disease_symptom_relations.parquet")
    q_rel_count = len(q_df)
    del q_df

    norm_rows: list[dict[str, Any]] = []
    raw_total_permitted = 0
    seen_dedup_keys: set[tuple[str, str, str, str]] = set()
    dup_count = 0
    unmapped_dis = 0
    unmapped_sym = 0

    for tier in ("unrestricted", "research_only"):
        rp = (mdr / "05_integrated" / tier / "disease_symptom_relations.parquet").as_posix()
        rel_df = con.execute(f"""
            SELECT relation_id, disease_id, symptom_id, relationship_type, symptom_presence_status,
                   probability_symptom_given_disease, probability_disease_given_symptom, original_probability,
                   probability_type, frequency_category, frequency_lower_bound, frequency_upper_bound,
                   likelihood_ratio_positive, likelihood_ratio_negative, numerator, denominator, sample_size,
                   age_group, sex, geographic_region, population_definition, source_dataset_id, source_record_id,
                   evidence_type, medical_validation_status, calculation_method, provenance_reference
            FROM read_parquet('{rp}')
        """).fetch_df()
        raw_total_permitted += len(rel_df)

        for rec in rel_df.to_dict("records"):
            raw_d = str(rec["disease_id"] or "").strip()
            raw_s = str(rec["symptom_id"] or "").strip()
            cdid = dis_lookup.get(raw_d) or dis_lookup.get(raw_d.replace("ICD10CM:", "ICD10:"))
            csid = sym_lookup.get(raw_s)
            if not cdid:
                unmapped_dis += 1
            if not csid:
                unmapped_sym += 1

            pol = "ABSENT" if (str(rec.get("symptom_presence_status") or "").upper() == "ABSENT" or "EXCLUD" in str(rec.get("relationship_type") or "").upper()) else "PRESENT"
            src = str(rec["source_dataset_id"] or "").strip().lower()
            dedup_k = (cdid or f"UNMAP_D:{raw_d}", csid or f"UNMAP_S:{raw_s}", src, pol)
            if dedup_k in seen_dedup_keys:
                dup_count += 1
                continue
            seen_dedup_keys.add(dedup_k)

            origin = _map_origin(src, rec.get("evidence_type"))
            rtype = _map_relation_type(rec.get("relationship_type"), pol, origin, sym_type_map.get(csid or ""), rec.get("frequency_category"))

            # Preserve strict license inheritance
            eff_lic = combine_license_profiles([tier, dis_lic_map.get(cdid or "", tier), sym_lic_map.get(csid or "", tier)])
            # Estimate quantitative value ONLY if present (NEVER fabricate)
            q_val = rec.get("probability_symptom_given_disease")
            if q_val is None or (isinstance(q_val, float) and pd.isna(q_val)):
                q_val = rec.get("original_probability")
            if q_val is not None and isinstance(q_val, float) and pd.isna(q_val):
                q_val = None

            lin = get_lineage_info(src)
            flags: list[str] = []
            if not cdid:
                flags.append("UNMAPPED_DISEASE")
            elif not dis_valid_map.get(cdid, True):
                flags.append("NON_DISEASE_CONCEPT_ENDPOINT")
            if not csid:
                flags.append("UNMAPPED_SYMPTOM")
            if lin["lineage_group"] in ("LIN_MONARCH_BIOLINK_AGG", "LIN_PRIMEKG_AGG", "LIN_HETIONET_AGG"):
                flags.append("AGGREGATED_KG_NOT_PROBABILITY")

            norm_rows.append({
                "relationship_id": str(rec["relation_id"]),
                "canonical_disease_id": cdid,
                "canonical_symptom_id": csid,
                "raw_disease_id": raw_d,
                "raw_symptom_id": raw_s,
                "is_valid_disease_target": bool(cdid and dis_valid_map.get(cdid, False)),
                "relationship_type": rtype,
                "evidence_polarity": pol,
                "probability_symptom_given_disease": float(rec["probability_symptom_given_disease"]) if rec.get("probability_symptom_given_disease") is not None and not pd.isna(rec.get("probability_symptom_given_disease")) else None,
                "probability_disease_given_symptom": float(rec["probability_disease_given_symptom"]) if rec.get("probability_disease_given_symptom") is not None and not pd.isna(rec.get("probability_disease_given_symptom")) else None,
                "quantitative_estimate": float(q_val) if q_val is not None else None,
                "estimate_type": str(rec.get("probability_type") or "NONE"),
                "frequency_category": str(rec.get("frequency_category")) if rec.get("frequency_category") and not pd.isna(rec.get("frequency_category")) else None,
                "frequency_lower_bound": float(rec["frequency_lower_bound"]) if rec.get("frequency_lower_bound") is not None and not pd.isna(rec.get("frequency_lower_bound")) else None,
                "frequency_upper_bound": float(rec["frequency_upper_bound"]) if rec.get("frequency_upper_bound") is not None and not pd.isna(rec.get("frequency_upper_bound")) else None,
                "numerator": int(rec["numerator"]) if rec.get("numerator") is not None and not pd.isna(rec.get("numerator")) else None,
                "denominator": int(rec["denominator"]) if rec.get("denominator") is not None and not pd.isna(rec.get("denominator")) else None,
                "sample_size": int(rec["sample_size"]) if rec.get("sample_size") is not None and not pd.isna(rec.get("sample_size")) else None,
                "age_group": str(rec["age_group"]) if rec.get("age_group") and not pd.isna(rec.get("age_group")) else None,
                "sex": str(rec["sex"]) if rec.get("sex") and not pd.isna(rec.get("sex")) else None,
                "geographic_region": str(rec["geographic_region"]) if rec.get("geographic_region") and not pd.isna(rec.get("geographic_region")) else None,
                "population_definition": str(rec["population_definition"]) if rec.get("population_definition") and not pd.isna(rec.get("population_definition")) else None,
                "source_dataset_id": src,
                "lineage_group": lin["lineage_group"],
                "source_record_id": str(rec.get("source_record_id") or ""),
                "evidence_origin": origin,
                "license_profile": eff_lic,
                "quality_flags": "|".join(flags) or "CLEAN",
            })

    con.close()
    rel_out_df = pd.DataFrame(norm_rows)

    # Detect cross-source polarity & large frequency conflicts WITHOUT averaging values (Section 28)
    pair_map: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for idx_r, row in enumerate(rel_out_df.to_dict("records")):
        if row["canonical_disease_id"] and row["canonical_symptom_id"]:
            pair_map.setdefault((row["canonical_disease_id"], row["canonical_symptom_id"]), []).append(row)

    conflict_rows: list[dict[str, Any]] = []
    for (cdid, csid), grp in pair_map.items():
        if len(grp) < 2:
            continue
        pols = {g["evidence_polarity"] for g in grp}
        srcs = sorted({g["source_dataset_id"] for g in grp})
        if len(pols) > 1:
            conflict_rows.append({
                "review_id": f"REV_CONFL_{hashlib.sha1(f'{cdid}|{csid}|POL'.encode()).hexdigest()[:12]}",
                "canonical_disease_id": cdid,
                "canonical_symptom_id": csid,
                "conflict_type": "EVIDENCE_POLARITY_CONFLICT",
                "sources_involved": "|".join(srcs),
                "source_estimates_summary": "; ".join(f"{g['source_dataset_id']}:{g['evidence_polarity']}(freq={g['frequency_category']})" for g in grp[:4]),
                "reason_for_ambiguity": "PRESENT_VS_EXPLICITLY_EXCLUDED_ACROSS_SOURCES",
                "proposed_action": "PRESERVE_SOURCE_SPECIFIC_FLAGS_FOR_CLINICAL_REVIEW",
                "reviewer_status": "PENDING_HUMAN_REVIEW",
                "reviewer_decision": None,
                "review_timestamp": None,
            })
        else:
            probs = [g["quantitative_estimate"] for g in grp if g["quantitative_estimate"] is not None]
            if len(probs) >= 2 and (max(probs) - min(probs)) >= 0.45:
                conflict_rows.append({
                    "review_id": f"REV_CONFL_{hashlib.sha1(f'{cdid}|{csid}|FREQ'.encode()).hexdigest()[:12]}",
                    "canonical_disease_id": cdid,
                    "canonical_symptom_id": csid,
                    "conflict_type": "LARGE_FREQUENCY_DISCREPANCY",
                    "sources_involved": "|".join(srcs),
                    "source_estimates_summary": "; ".join(f"{g['source_dataset_id']}:{g['quantitative_estimate']}" for g in grp[:4] if g["quantitative_estimate"] is not None),
                    "reason_for_ambiguity": f"FREQUENCY_SPREAD_{round(max(probs)-min(probs), 3)}",
                    "proposed_action": "KEEP_POPULATION_SPECIFIC_ESTIMATES_DO_NOT_AVERAGE",
                    "reviewer_status": "PENDING_HUMAN_REVIEW",
                    "reviewer_decision": None,
                    "review_timestamp": None,
                })

    pq.write_table(pa.Table.from_pandas(rel_out_df, preserve_index=False), out_dir / "relationships" / "disease_symptom_relationships.parquet")
    (out_dir / "relationships" / "unrestricted").mkdir(parents=True, exist_ok=True)
    unres_rel = rel_out_df[rel_out_df["license_profile"] == "unrestricted"]
    pq.write_table(pa.Table.from_pandas(unres_rel, preserve_index=False), out_dir / "relationships" / "unrestricted" / "disease_symptom_relationships.parquet")

    confl_df = pd.DataFrame(conflict_rows) if conflict_rows else pd.DataFrame(columns=["review_id", "canonical_disease_id", "canonical_symptom_id", "conflict_type", "sources_involved", "source_estimates_summary", "reason_for_ambiguity", "proposed_action", "reviewer_status", "reviewer_decision", "review_timestamp"])
    pq.write_table(pa.Table.from_pandas(confl_df, preserve_index=False), out_dir / "review_queues" / "conflicting_relationship_review_queue.parquet")

    # Corroboration stats (independent lineage groups >= 2)
    indep_corrob_pairs = sum(1 for grp in pair_map.values() if len({g["lineage_group"] for g in grp}) >= 2)
    same_lin_overlap_pairs = sum(1 for grp in pair_map.values() if len({g["source_dataset_id"] for g in grp}) >= 2 and len({g["lineage_group"] for g in grp}) == 1)

    return {
        "raw_permitted_relations_scanned": raw_total_permitted,
        "normalized_unique_relations": len(rel_out_df),
        "duplicate_relations_collapsed": dup_count,
        "quarantined_relations_isolated": q_rel_count,
        "unrestricted_normalized_relations": len(unres_rel),
        "research_only_normalized_relations": int((rel_out_df["license_profile"] == "research_only").sum()),
        "unmapped_disease_endpoints": unmapped_dis,
        "unmapped_symptom_endpoints": unmapped_sym,
        "relationship_type_counts": rel_out_df["relationship_type"].value_counts().to_dict(),
        "evidence_polarity_counts": rel_out_df["evidence_polarity"].value_counts().to_dict(),
        "evidence_origin_counts": rel_out_df["evidence_origin"].value_counts().to_dict(),
        "conflicting_relationships_detected": len(confl_df),
        "conflict_type_counts": confl_df["conflict_type"].value_counts().to_dict() if len(confl_df) else {},
        "independently_corroborated_pairs": indep_corrob_pairs,
        "shared_lineage_non_independent_pairs": same_lin_overlap_pairs,
    }
