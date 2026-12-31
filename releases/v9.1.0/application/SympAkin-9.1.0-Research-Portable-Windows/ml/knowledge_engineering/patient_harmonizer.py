"""Stages 10 & 23: Patient-Level Dataset Qualification, Demographics, Comorbidity & Harmonization Spec."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb


def qualify_patient_datasets(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Audit every patient dataset across license tiers for diagnosis reliability, negative evidence & harmonization."""
    mdr = ROOT / "medical_data_repository"
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet", columns=["canonical_disease_id", "is_valid_disease_target", "license_profile"])
    dis_raw = pd.read_parquet(out_dir / "canonical_diseases" / "raw_to_canonical_disease_map.parquet", columns=["raw_disease_id", "canonical_disease_id"])
    dis_cw = pd.read_parquet(out_dir / "crosswalks" / "disease_ontology_crosswalk.parquet", columns=["external_code", "canonical_disease_id"])

    dis_lookup: dict[str, str] = {}
    for k, v in zip(dis_cw["external_code"], dis_cw["canonical_disease_id"]):
        if k:
            dis_lookup[str(k)] = str(v)
    for k, v in zip(dis_raw["raw_disease_id"], dis_raw["canonical_disease_id"]):
        if k:
            dis_lookup.setdefault(str(k), str(v))
    valid_map = dict(zip(can_dis["canonical_disease_id"], can_dis["is_valid_disease_target"]))

    con = connect_bounded_duckdb(cfg)
    source_profiles: list[dict[str, Any]] = []
    dis_case_stats: dict[str, dict[str, Any]] = {}

    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        pp = (mdr / "05_integrated" / tier / "patients.parquet").as_posix()
        pe = (mdr / "05_integrated" / tier / "patient_evidence.parquet").as_posix()
        ddx_p = (mdr / "05_integrated" / tier / "differential_diagnoses.parquet").as_posix()

        # Patient summary by source
        rows = con.execute(f"""
            SELECT source_dataset_id, MAX(data_origin) orig, MAX(diagnosis_status) dx_stat,
                   COUNT(*) cases, COUNT(DISTINCT original_patient_id) uniq_pats,
                   COUNT(diagnosis_id) n_dx, COUNT(DISTINCT diagnosis_id) uniq_dx,
                   COUNT(age) age_n, COUNT(sex) sex_n,
                   SUM(CASE WHEN age IS NOT NULL AND age < 18 THEN 1 ELSE 0 END) ped_n,
                   SUM(CASE WHEN age IS NOT NULL AND age >= 65 THEN 1 ELSE 0 END) elder_n,
                   COUNT(medical_history) mh_n, COUNT(DISTINCT original_split) n_splits
            FROM read_parquet('{pp}')
            GROUP BY 1
        """).fetchall()

        # Evidence polarity per source
        ev_map = {
            str(r[0]): {"pos": int(r[1]), "neg": int(r[2]), "unk": int(r[3]), "n_ev_cases": int(r[4])}
            for r in con.execute(f"""
                SELECT source_dataset_id,
                       SUM(CASE WHEN presence_status='PRESENT' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN presence_status='ABSENT' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN presence_status IN ('UNKNOWN','UNCERTAIN') THEN 1 ELSE 0 END),
                       COUNT(DISTINCT patient_id)
                FROM read_parquet('{pe}') GROUP BY 1
            """).fetchall() if r[0]
        }

        diff_map: dict[str, int] = {}
        if Path(ddx_p).exists():
            for s, c in con.execute(f"SELECT source_dataset_id, COUNT(*) FROM read_parquet('{ddx_p}') GROUP BY 1").fetchall():
                diff_map[str(s)] = int(c)

        for r in rows:
            sid = str(r[0])
            ev = ev_map.get(sid, {"pos": 0, "neg": 0, "unk": 0, "n_ev_cases": 0})
            cases = int(r[3])
            uniq_dx = int(r[6])
            is_diff_label = "DIFFERENTIAL" in str(r[2] or "").upper()
            # Genuine usable diagnosis requires: unrestricted/research_only, >=2 distinct labels, patient_evidence present, non-differential target
            usable_supervised = bool(
                tier in ("unrestricted", "research_only")
                and uniq_dx >= 2
                and ev["n_ev_cases"] > 0
                and not is_diff_label
                and sid not in ("nhanes",)
            )
            source_profiles.append({
                "source_dataset_id": sid,
                "license_profile": tier,
                "data_origin": str(r[1]),
                "diagnosis_status": str(r[2] or "UNKNOWN"),
                "cases": cases,
                "unique_patients": int(r[4]),
                "labeled_cases": int(r[5]),
                "distinct_raw_diagnoses": uniq_dx,
                "age_nonnull_cases": int(r[7]),
                "sex_nonnull_cases": int(r[8]),
                "pediatric_cases": int(r[9]),
                "elderly_cases": int(r[10]),
                "cases_with_patient_evidence": ev["n_ev_cases"],
                "positive_observations": ev["pos"],
                "explicit_negative_observations": ev["neg"],
                "unknown_uncertain_observations": ev["unk"],
                "differential_rows": diff_map.get(sid, 0),
                "official_splits": int(r[11]),
                "usable_for_supervised_training": usable_supervised,
                "multilabel_confirmed_available": False,
                "differential_only_not_confirmed": is_diff_label,
            })

        # Aggregate disease-level usable patient case counts ONLY for permitted tiers (unrestricted + research_only)
        if tier in ("unrestricted", "research_only"):
            drows = con.execute(f"""
                WITH ev_cases AS (
                    SELECT source_dataset_id, patient_id,
                           SUM(CASE WHEN presence_status='PRESENT' THEN 1 ELSE 0 END) n_pos,
                           SUM(CASE WHEN presence_status='ABSENT' THEN 1 ELSE 0 END) n_neg
                    FROM read_parquet('{pe}')
                    GROUP BY 1, 2
                )
                SELECT p.source_dataset_id, p.diagnosis_id, p.diagnosis_status, p.data_origin,
                       COUNT(*) total_cases,
                       COUNT(DISTINCT p.original_patient_id) uniq_patients,
                       SUM(CASE WHEN e.patient_id IS NOT NULL THEN 1 ELSE 0 END) cases_with_ev,
                       SUM(COALESCE(e.n_pos, 0)) tot_pos,
                       SUM(COALESCE(e.n_neg, 0)) tot_neg,
                       SUM(CASE WHEN p.age IS NOT NULL OR p.sex IS NOT NULL THEN 1 ELSE 0 END) demo_cases
                FROM read_parquet('{pp}') p
                LEFT JOIN ev_cases e ON p.source_dataset_id = e.source_dataset_id AND p.patient_id = e.patient_id
                WHERE p.diagnosis_id IS NOT NULL
                GROUP BY 1, 2, 3, 4
            """).fetchall()
            for s, dx, dx_st, dorig, tot_c, uniq_p, ev_c, tpos, tneg, d_c in drows:
                if str(s) == "nhanes" or "DIFFERENTIAL" in str(dx_st or "").upper():
                    continue
                cdid = dis_lookup.get(str(dx)) or dis_lookup.get(str(dx).replace("ICD10CM:", "ICD10:"))
                if not cdid:
                    continue
                ent = dis_case_stats.setdefault(cdid, {
                    "canonical_disease_id": cdid,
                    "is_valid_disease_target": bool(valid_map.get(cdid, False)),
                    "total_labeled_cases": 0,
                    "usable_cases_with_evidence": 0,
                    "unique_patients_with_evidence": 0,
                    "synthetic_cases": 0,
                    "real_clinical_cases": 0,
                    "curated_report_cases": 0,
                    "positive_obs": 0,
                    "explicit_negative_obs": 0,
                    "demographic_cases": 0,
                    "sources": set(),
                })
                ent["total_labeled_cases"] += int(tot_c)
                if int(ev_c) > 0:
                    ent["usable_cases_with_evidence"] += int(ev_c)
                    ent["unique_patients_with_evidence"] += int(uniq_p)
                if str(dorig) == "SYNTHETIC_PROBABILISTIC" or str(s) in ("ddxplus", "mddial"):
                    ent["synthetic_cases"] += int(tot_c)
                elif str(dorig) == "REAL_CLINICAL":
                    ent["real_clinical_cases"] += int(tot_c)
                else:
                    ent["curated_report_cases"] += int(tot_c)
                ent["positive_obs"] += int(tpos)
                ent["explicit_negative_obs"] += int(tneg)
                ent["demographic_cases"] += int(d_c)
                ent["sources"].add(str(s))

    con.close()

    src_df = pd.DataFrame(source_profiles)
    pq.write_table(pa.Table.from_pandas(src_df, preserve_index=False), out_dir / "patient_cases" / "patient_dataset_qualification.parquet")

    dis_pat_rows = [{**v, "sources": "|".join(sorted(v["sources"]))} for v in dis_case_stats.values()]
    dis_pat_df = pd.DataFrame(dis_pat_rows) if dis_pat_rows else pd.DataFrame(columns=["canonical_disease_id"])
    pq.write_table(pa.Table.from_pandas(dis_pat_df, preserve_index=False), out_dir / "patient_cases" / "disease_patient_case_summary.parquet")

    # Document harmonized patient schema spec (without duplicating 26M rows!)
    harmonized_schema = {
        "schema_version": "5.0.0-a",
        "materialization_policy": "VIEW_AND_STREAMING_BACKED_ZERO_DUPLICATION",
        "canonical_fields": [
            "internal_patient_record_id", "surrogate_patient_id", "source_dataset_id",
            "canonical_disease_id", "disease_target_status", "canonical_symptom_observations",
            "original_symptom_observations", "presence_status_6val", "clinical_attributes",
            "demographic_attributes", "temporal_context", "clinical_setting",
            "evidence_origin", "split_assignment", "license_profile", "provenance_reference",
        ],
    }

    qual_srcs = src_df[src_df["usable_for_supervised_training"]]
    return {
        "total_patient_sources": len(src_df),
        "qualified_supervised_sources": int(len(qual_srcs)),
        "qualified_supervised_source_names": qual_srcs["source_dataset_id"].tolist(),
        "qualified_total_cases": int(qual_srcs["cases"].sum()),
        "real_patient_cases_permitted_tiers": int(src_df[(src_df["license_profile"].isin(["unrestricted", "research_only"])) & (src_df["data_origin"] == "REAL_CLINICAL")]["cases"].sum()),
        "real_patient_cases_with_usable_dx_and_ev": int(qual_srcs[qual_srcs["data_origin"] == "REAL_CLINICAL"]["cases"].sum()),
        "synthetic_patient_cases_permitted_tiers": int(src_df[(src_df["license_profile"].isin(["unrestricted", "research_only"])) & (src_df["source_dataset_id"].isin(["ddxplus", "mddial", "agentclinic"]))]["cases"].sum()),
        "quarantined_patient_cases": int(src_df[src_df["license_profile"] == "unverified_quarantine"]["cases"].sum()),
        "diseases_with_usable_patient_data": int((dis_pat_df["usable_cases_with_evidence"] > 0).sum()) if len(dis_pat_df) else 0,
        "harmonized_schema": harmonized_schema,
    }
