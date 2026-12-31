"""Stages 9 & 20: Quantitative Medical Evidence & Disease Prior Availability Qualification (Sections 19 & 20)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb


def qualify_quantitative_evidence_and_priors(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Qualify genuine statistical evidence vs association scores & audit real/synthetic/unknown priors."""
    mdr = ROOT / "medical_data_repository"
    rel_df = pd.read_parquet(out_dir / "relationships" / "disease_symptom_relationships.parquet")

    # Classify each relationship cleanly into rigorous quantitative usability
    def _classify_quant(row: pd.Series) -> tuple[str, bool, bool]:
        etype = str(row["estimate_type"] or "NONE")
        src = str(row["source_dataset_id"] or "")
        if row["probability_symptom_given_disease"] is not None and not pd.isna(row["probability_symptom_given_disease"]):
            return "EMPIRICAL_CASE_SERIES_RATIO", True, True
        if src == "ddxplus":
            return "SYNTHETIC_CPT_LIKELIHOOD_IN_MODEL", True, False
        if row["frequency_lower_bound"] is not None and not pd.isna(row["frequency_lower_bound"]):
            return "FREQUENCY_BAND_INTERVAL", True, False
        if etype == "HPO_FREQUENCY_TERM":
            return "QUALITATIVE_FREQUENCY_CATEGORY", True, False
        if etype == "CONSENSUS_LIKELIHOOD_CATEGORY":
            return "QUALITATIVE_FREQUENCY_CATEGORY", True, False
        if etype == "LITERATURE_COOCCURRENCE_TFIDF":
            return "ASSOCIATION_SCORE_ONLY", False, False
        if etype == "DATASET_RECORD_FREQUENCY_NOT_POPULATION_PROBABILITY":
            return "SAMPLE_PROPORTION_UNVERIFIED_POPULATION", False, False
        if etype in ("GRAPH_EDGE_BINARY", "KG_EDGE_CURATED"):
            return "NO_QUANTITATIVE_EVIDENCE_BINARY_EDGE", False, False
        return "NO_QUANTITATIVE_EVIDENCE", False, False

    q_types, is_quant_usable, has_exact_ratio = [], [], []
    for _, r in rel_df.iterrows():
        qt, qu, ex = _classify_quant(r)
        q_types.append(qt)
        is_quant_usable.append(qu)
        has_exact_ratio.append(ex)

    q_df = rel_df[[
        "relationship_id", "canonical_disease_id", "canonical_symptom_id", "is_valid_disease_target",
        "evidence_polarity", "probability_symptom_given_disease", "quantitative_estimate",
        "frequency_category", "frequency_lower_bound", "frequency_upper_bound",
        "numerator", "denominator", "sample_size", "source_dataset_id", "lineage_group",
        "evidence_origin", "license_profile",
    ]].copy()
    q_df["qualified_estimate_category"] = q_types
    q_df["supports_quantitative_reasoning"] = is_quant_usable
    q_df["has_exact_conditional_ratio"] = has_exact_ratio

    # Export usable quantitative subset (never inventing values)
    quant_only = q_df[q_df["supports_quantitative_reasoning"]].copy()
    pq.write_table(pa.Table.from_pandas(quant_only, preserve_index=False), out_dir / "quantitative_evidence" / "quantitative_medical_evidence.parquet")

    # Audit Disease Priors across all canonical diseases + DDXPlus + CDC clinical datasets
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet", columns=["canonical_disease_id", "preferred_name", "is_ddxplus_baseline", "license_profile"])
    dis_cw = pd.read_parquet(out_dir / "crosswalks" / "disease_ontology_crosswalk.parquet", columns=["canonical_disease_id", "external_code"])
    con = connect_bounded_duckdb(cfg)

    # Check actual prevalence.parquet in core (WHO GHO indicator definitions ONLY!)
    prev_types = con.execute(f"SELECT DISTINCT measurement_type FROM read_parquet('{(mdr/'05_integrated/research_ready_core/prevalence.parquet').as_posix()}')").fetchall()

    # Patient-level dataset class frequencies (NOT general population prevalence!)
    dis_lookup = dict(zip(dis_cw["external_code"].astype(str), dis_cw["canonical_disease_id"]))
    prior_sources_by_dis: dict[str, dict[str, Any]] = {}
    for tier in ("unrestricted", "research_only"):
        pp = (mdr / "05_integrated" / tier / "patients.parquet").as_posix()
        rows = con.execute(f"SELECT source_dataset_id, diagnosis_id, COUNT(*) c FROM read_parquet('{pp}') WHERE diagnosis_id IS NOT NULL GROUP BY 1,2").fetchall()
        src_totals: dict[str, int] = {}
        for s, _, c in rows:
            src_totals[str(s)] = src_totals.get(str(s), 0) + int(c)
        for s, dx, c in rows:
            if str(s) == "nhanes":
                continue
            cdid = dis_lookup.get(str(dx)) or dis_lookup.get(str(dx).replace("ICD10CM:", "ICD10:"))
            if not cdid:
                continue
            ptype = "SYNTHETIC_SIMULATOR_CLASS_DIST" if str(s) == "ddxplus" else ("CLINICAL_SETTING_SAMPLE_FREQUENCY" if str(s) in ("nhamcs", "namcs", "mimic_iv_ed_demo") else "RESEARCH_DATASET_CLASS_FREQUENCY")
            ent = prior_sources_by_dis.setdefault(cdid, {"prior_type": ptype, "source": str(s), "freq": round(int(c) / max(1, src_totals[str(s)]), 6), "sample_n": int(c)})
            if str(s) in ("nhamcs", "namcs"):
                ent.update({"prior_type": ptype, "source": str(s), "freq": round(int(c) / max(1, src_totals[str(s)]), 6), "sample_n": int(c)})

    con.close()

    prior_rows: list[dict[str, Any]] = []
    for rec in can_dis.to_dict("records"):
        cdid = rec["canonical_disease_id"]
        pr = prior_sources_by_dis.get(cdid)
        prior_rows.append({
            "canonical_disease_id": cdid,
            "preferred_name": rec["preferred_name"],
            "license_profile": rec["license_profile"],
            "prior_availability_type": pr["prior_type"] if pr else "UNKNOWN_PRIOR",
            "population_prevalence_available": False,
            "dataset_class_frequency": pr["freq"] if pr else None,
            "sample_n": pr["sample_n"] if pr else 0,
            "prior_source": pr["source"] if pr else None,
            "clinical_setting": ("US_ED_AMBULATORY_VISIT_SAMPLE" if (pr and pr["source"] in ("nhamcs", "namcs")) else ("SYNTHETIC_DDXPLUS" if rec["is_ddxplus_baseline"] else "UNSPECIFIED")),
            "usable_as_real_world_prior": False,
        })

    prior_df = pd.DataFrame(prior_rows)
    pq.write_table(pa.Table.from_pandas(prior_df, preserve_index=False), out_dir / "quantitative_evidence" / "disease_prior_availability.parquet")

    return {
        "total_normalized_relations": len(q_df),
        "quantitative_usable_relations": len(quant_only),
        "quantitative_by_category": q_df["qualified_estimate_category"].value_counts().to_dict(),
        "who_gho_prevalence_measurement_types": [r[0] for r in prev_types],
        "prior_availability_breakdown": prior_df["prior_availability_type"].value_counts().to_dict(),
        "true_population_prevalence_diseases": 0,
    }
