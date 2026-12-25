"""Stage 4: Exhaustive 147-Source Reasoning Suitability & Evidence Origin Audit (Sections 9 & 10)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb
from ml.knowledge_engineering.license_policy import classify_registry_license_profile
from ml.knowledge_engineering.source_lineage import get_lineage_info

# Explicit Reasoning Suitability Categories (Section 9)
SUITABILITY_OVERRIDES: dict[str, tuple[str, str]] = {
    "ddxplus": ("SYNTHETIC_PATIENT_SUPERVISED_LEARNING", "SYNTHETIC_PATIENT_OBSERVATION"),
    "open_xddx": ("EVALUATION_ONLY", "SYNTHETIC_PATIENT_OBSERVATION"),
    "agentclinic": ("EVALUATION_ONLY", "SYNTHETIC_PATIENT_OBSERVATION"),
    "semigran_45": ("EVALUATION_ONLY", "CURATED_CLINICAL_ASSOCIATION"),
    "phenopacket_store": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "nhamcs": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "namcs": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "nhanes": ("UNSUITABLE_FOR_MEDICAL_REASONING", "REAL_CLINICAL_OBSERVATION"),
    "mimic_iv_ed_demo": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "scin": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "mddial": ("SYNTHETIC_PATIENT_SUPERVISED_LEARNING", "SYNTHETIC_PATIENT_OBSERVATION"),
    "pmc_patients": ("EVALUATION_ONLY", "LITERATURE_EXTRACTED_RELATIONSHIP"),
    "synapse_csympdata": ("CLINICAL_TERMINOLOGY", "REAL_CLINICAL_OBSERVATION"),
    "uci_heart_disease": ("UNSUITABLE_FOR_MEDICAL_REASONING", "REAL_CLINICAL_OBSERVATION"),
    "uci_z_alizadeh_sani": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "uci_dermatology": ("PATIENT_LEVEL_SUPERVISED_LEARNING", "REAL_CLINICAL_OBSERVATION"),
    "orphadata_phenotypes": ("QUANTITATIVE_STATISTICAL_EVIDENCE", "PUBLISHED_STATISTICAL_ESTIMATE"),
    "hoom": ("QUANTITATIVE_STATISTICAL_EVIDENCE", "PUBLISHED_STATISTICAL_ESTIMATE"),
    "hpo_phenotype_hpoa": ("QUANTITATIVE_STATISTICAL_EVIDENCE", "PUBLISHED_STATISTICAL_ESTIMATE"),
    "bodhi_s": ("QUANTITATIVE_STATISTICAL_EVIDENCE", "CURATED_CLINICAL_ASSOCIATION"),
    "bodhi_m": ("MEDICAL_EXPLANATION", "CURATED_CLINICAL_ASSOCIATION"),
    "hsdn": ("DISEASE_SYMPTOM_ASSOCIATION", "LITERATURE_EXTRACTED_RELATIONSHIP"),
    "primekg": ("KNOWLEDGE_GRAPH", "KNOWLEDGE_GRAPH_ASSOCIATION"),
    "monarch_initiative": ("KNOWLEDGE_GRAPH", "KNOWLEDGE_GRAPH_ASSOCIATION"),
    "hetionet": ("KNOWLEDGE_GRAPH", "KNOWLEDGE_GRAPH_ASSOCIATION"),
    "ctd": ("KNOWLEDGE_GRAPH", "KNOWLEDGE_GRAPH_ASSOCIATION"),
    "mondo": ("ONTOLOGY_HIERARCHY", "ONTOLOGY_RELATIONSHIP"),
    "disease_ontology": ("ONTOLOGY_HIERARCHY", "ONTOLOGY_RELATIONSHIP"),
    "ordo": ("ONTOLOGY_HIERARCHY", "ONTOLOGY_RELATIONSHIP"),
    "hpo": ("ONTOLOGY_HIERARCHY", "ONTOLOGY_RELATIONSHIP"),
    "symptom_ontology": ("ONTOLOGY_HIERARCHY", "ONTOLOGY_RELATIONSHIP"),
    "mesh": ("CLINICAL_TERMINOLOGY", "TERMINOLOGY_MAPPING"),
    "icd10": ("CLINICAL_TERMINOLOGY", "TERMINOLOGY_MAPPING"),
    "ctcae_v5": ("CLINICAL_TERMINOLOGY", "TERMINOLOGY_MAPPING"),
    "pro_ctcae": ("QUESTION_GENERATION", "CURATED_CLINICAL_ASSOCIATION"),
    "bangla_disease_symptom": ("DISEASE_SYMPTOM_ASSOCIATION", "WEAKLY_EXTRACTED_RELATIONSHIP"),
    "abhishekgodara_symptoms_to_diseases": ("UNSUITABLE_FOR_MEDICAL_REASONING", "SYNTHETIC_PATIENT_OBSERVATION"),
    "nlice": ("UNSUITABLE_FOR_MEDICAL_REASONING", "SYNTHETIC_PATIENT_OBSERVATION"),
    "columbia_dskb": ("DISEASE_SYMPTOM_ASSOCIATION", "WEAKLY_EXTRACTED_RELATIONSHIP"),
    "dxy": ("EVALUATION_ONLY", "WEAKLY_EXTRACTED_RELATIONSHIP"),
    "mz_4": ("EVALUATION_ONLY", "WEAKLY_EXTRACTED_RELATIONSHIP"),
    "mz_10": ("EVALUATION_ONLY", "WEAKLY_EXTRACTED_RELATIONSHIP"),
    "dhivyeshrk_disease_symptom": ("UNSUITABLE_FOR_MEDICAL_REASONING", "UNKNOWN_ORIGIN"),
    "kaushil268_disease_prediction": ("UNSUITABLE_FOR_MEDICAL_REASONING", "UNKNOWN_ORIGIN"),
    "itachi9604_disease_symptom": ("UNSUITABLE_FOR_MEDICAL_REASONING", "UNKNOWN_ORIGIN"),
    "sibamsamanta07_disease_symptom": ("UNSUITABLE_FOR_MEDICAL_REASONING", "UNKNOWN_ORIGIN"),
    "sympscan": ("UNSUITABLE_FOR_MEDICAL_REASONING", "SYNTHETIC_PATIENT_OBSERVATION"),
    "symcat": ("UNSUITABLE_FOR_MEDICAL_REASONING", "SYNTHETIC_PATIENT_OBSERVATION"),
    "who_gho": ("UNSUITABLE_FOR_MEDICAL_REASONING", "PUBLISHED_STATISTICAL_ESTIMATE"),
    "faers": ("UNSUITABLE_FOR_MEDICAL_REASONING", "REAL_CLINICAL_OBSERVATION"),
    "openfda_drug_labels": ("MEDICAL_EXPLANATION", "CURATED_CLINICAL_ASSOCIATION"),
    "sider": ("MEDICAL_EXPLANATION", "CURATED_CLINICAL_ASSOCIATION"),
    "cadec": ("MEDICAL_EXPLANATION", "REAL_CLINICAL_OBSERVATION"),
    "mtsamples": ("MEDICAL_EXPLANATION", "REAL_CLINICAL_OBSERVATION"),
    "medlineplus_genetics": ("MEDICAL_EXPLANATION", "CURATED_CLINICAL_ASSOCIATION"),
    "medlineplus_topics": ("MEDICAL_EXPLANATION", "CURATED_CLINICAL_ASSOCIATION"),
    "ncbi_disease": ("CLINICAL_TERMINOLOGY", "LITERATURE_EXTRACTED_RELATIONSHIP"),
}


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None or (isinstance(val, float) and pd.isna(val)) or pd.isna(val):
        return default
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def _classify_suitability_and_origin(row: pd.Series, integrated_tier: str | None, obs_stats: dict[str, int]) -> tuple[str, str, str]:
    sid = str(row["dataset_id"]).strip().lower()
    if sid in SUITABILITY_OVERRIDES:
        suit, orig = SUITABILITY_OVERRIDES[sid]
        excl = "" if suit != "UNSUITABLE_FOR_MEDICAL_REASONING" else "No usable labeled diagnostic target or unverified derivative/pharmacovigilance-only scope"
        return suit, orig, excl

    dl = str(row.get("download_status") or "")
    cat = str(row.get("category") or "").lower()
    dorig = str(row.get("data_origin") or "").upper()
    if dl in ("CREDENTIALING_REQUIRED", "AUTHENTICATION_REQUIRED", "LICENSE_ACCEPTANCE_REQUIRED", "SOURCE_UNAVAILABLE", "MANUAL_ACTION_REQUIRED", "NOT_A_DOWNLOADABLE_DATASET"):
        return "RESTRICTED_OR_UNAVAILABLE", "UNKNOWN_ORIGIN", f"Not locally downloadable ({dl})"

    # Map category/origin for exam QA, dialogues, NER, ontologies, etc.
    if "exam" in cat or "qa" in cat or "medqa" in sid or "medmcqa" in sid or "pubmedqa" in sid or "mmlu" in sid or "medexqa" in sid:
        return "UNSUITABLE_FOR_MEDICAL_REASONING", "UNKNOWN_ORIGIN", "Medical exam or literature QA; prohibited as patient-level diagnostic training"
    if "ontology" in cat or "terminology" in cat or "corpus" in cat or "ner" in cat or "chv" in sid:
        orig = "LITERATURE_EXTRACTED_RELATIONSHIP" if "corpus" in cat or "LITERATURE" in dorig else ("ONTOLOGY_RELATIONSHIP" if "ontology" in cat else "TERMINOLOGY_MAPPING")
        return ("ONTOLOGY_HIERARCHY" if "ontology" in cat else "CLINICAL_TERMINOLOGY"), orig, ""
    if "question" in cat or "dialogue" in cat or "consultation" in cat:
        if _safe_int(row.get("number_of_questions")) > 0:
            return "QUESTION_GENERATION", "SYNTHETIC_PATIENT_OBSERVATION" if "SYNTH" in dorig else "WEAKLY_EXTRACTED_RELATIONSHIP", ""
        return "MEDICAL_EXPLANATION", "WEAKLY_EXTRACTED_RELATIONSHIP", "Consultation/dialogue text without verified structured disease-symptom inference table"
    if obs_stats.get("relations", 0) > 0:
        return "DISEASE_SYMPTOM_ASSOCIATION", "CURATED_CLINICAL_ASSOCIATION", ""
    return "UNSUITABLE_FOR_MEDICAL_REASONING", "UNKNOWN_ORIGIN", "Metadata/support dataset without structured diagnostic schema"


def run_source_reasoning_audit(out_csv: Path, out_lineage_parquet: Path, out_patient_registry_parquet: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Audit all 147 canonical sources using registry metadata + live DuckDB integrated statistics."""
    mdr = ROOT / "medical_data_repository"
    reg = pd.read_csv(mdr / "01_registry" / "master_dataset_registry.csv")
    con = connect_bounded_duckdb(cfg)

    obs: dict[str, dict[str, Any]] = {}
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        for tbl in ("diseases", "symptoms", "disease_symptom_relations", "patients", "patient_evidence", "differential_diagnoses", "questions"):
            p = mdr / "05_integrated" / tier / f"{tbl}.parquet"
            if not p.exists():
                continue
            rows = con.execute(f"SELECT source_dataset_id, COUNT(*) FROM read_parquet('{p.as_posix()}') GROUP BY 1").fetchall()
            for s, c in rows:
                if not s:
                    continue
                k = str(s).strip().lower()
                ent = obs.setdefault(k, {"tier": tier, "diseases": 0, "symptoms": 0, "relations": 0, "patients": 0, "patient_evidence": 0, "differential_diagnoses": 0, "questions": 0})
                if tier != "unrestricted" and ent["tier"] == "unrestricted":
                    pass
                else:
                    ent["tier"] = tier
                key_name = "relations" if tbl == "disease_symptom_relations" else tbl
                ent[key_name] = ent.get(key_name, 0) + int(c)

    # Check actual patient evidence polarity + splits per source
    pat_details: dict[str, dict[str, Any]] = {}
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        pp = (mdr / "05_integrated" / tier / "patients.parquet").as_posix()
        pe = (mdr / "05_integrated" / tier / "patient_evidence.parquet").as_posix()
        prows = con.execute(f"""
            SELECT source_dataset_id, MAX(data_origin), COUNT(*) n_cases, COUNT(DISTINCT original_patient_id) uniq_pat,
                   COUNT(diagnosis_id) n_dx, COUNT(DISTINCT diagnosis_id) uniq_dx,
                   COUNT(age) n_age, COUNT(sex) n_sex, COUNT(DISTINCT original_split) n_splits
            FROM read_parquet('{pp}') GROUP BY 1
        """).fetchall()
        erows = con.execute(f"""
            SELECT source_dataset_id,
                   SUM(CASE WHEN presence_status='PRESENT' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN presence_status='ABSENT' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN presence_status IN ('UNKNOWN','UNCERTAIN') THEN 1 ELSE 0 END)
            FROM read_parquet('{pe}') GROUP BY 1
        """).fetchall()
        emap = {str(r[0]).lower(): {"pos": int(r[1]), "neg": int(r[2]), "unk": int(r[3])} for r in erows if r[0]}
        for r in prows:
            sid = str(r[0]).lower()
            ev = emap.get(sid, {"pos": 0, "neg": 0, "unk": 0})
            pat_details[sid] = {
                "source_dataset_id": sid,
                "license_profile": tier,
                "data_origin": str(r[1] or "UNKNOWN"),
                "case_count": int(r[2]),
                "unique_patients": int(r[3]),
                "labeled_dx_count": int(r[4]),
                "distinct_dx_count": int(r[5]),
                "age_coverage": round(int(r[6]) / max(1, int(r[2])), 4),
                "sex_coverage": round(int(r[7]) / max(1, int(r[2])), 4),
                "distinct_splits": int(r[8]),
                "positive_obs": ev["pos"],
                "explicit_negative_obs": ev["neg"],
                "unknown_uncertain_obs": ev["unk"],
                "usable_for_supervised_dx": bool(int(r[5]) >= 2 and (ev["pos"] + ev["neg"]) > 0 and sid not in ("nhanes", "mz_4", "mz_10", "dxy")),
            }

    con.close()

    audited_rows: list[dict[str, Any]] = []
    lineage_inputs: list[dict[str, Any]] = []
    for _, r in reg.iterrows():
        sid = str(r["dataset_id"]).strip().lower()
        st = obs.get(sid, {})
        tier = st.get("tier")
        lic_prof = classify_registry_license_profile(r.get("commercial_use_status"), r.get("research_use_status"), r.get("download_status"), integrated_tier=tier)
        suit, orig, excl_reason = _classify_suitability_and_origin(r, tier, st)
        lin = get_lineage_info(sid)
        pinfo = pat_details.get(sid, {})
        rec_count = int(sum(st.get(k, 0) for k in ("diseases", "symptoms", "relations", "patients", "patient_evidence", "differential_diagnoses", "questions"))) or _safe_int(r.get("number_of_records"))
        audited_rows.append({
            "dataset_id": sid,
            "canonical_dataset_name": str(r.get("canonical_dataset_name") or ""),
            "official_repository": str(r.get("official_repository") or ""),
            "source_version": str(r.get("dataset_version") or ""),
            "download_status": str(r.get("download_status") or ""),
            "license": str(r.get("license") or ""),
            "license_profile": lic_prof,
            "commercial_use_status": str(r.get("commercial_use_status") or ""),
            "research_use_status": str(r.get("research_use_status") or ""),
            "data_formats": str(r.get("file_formats") or ""),
            "integrated_record_count": rec_count,
            "patient_cases_integrated": int(st.get("patients", 0)),
            "distinct_diagnoses_in_cases": int(pinfo.get("distinct_dx_count", 0)),
            "relations_integrated": int(st.get("relations", 0)),
            "has_explicit_negative_evidence": (not pd.isna(r.get("contains_negative_evidence")) and bool(r.get("contains_negative_evidence"))) or _safe_int(pinfo.get("explicit_negative_obs")) > 0,
            "has_symptom_probabilities": (not pd.isna(r.get("contains_symptom_probabilities")) and bool(r.get("contains_symptom_probabilities"))),
            "has_demographics": (not pd.isna(r.get("contains_demographics")) and bool(r.get("contains_demographics"))),
            "data_origin": str(r.get("data_origin") or ""),
            "evidence_origin": orig,
            "reasoning_suitability": suit,
            "lineage_group": lin["lineage_group"],
            "origin_family": lin["origin_family"],
            "known_limitations": str(r.get("limitations") or ""),
            "exclusion_reason": excl_reason,
        })
        lineage_inputs.append({"source_dataset_id": sid, "license_profile": lic_prof, "data_origin": str(r.get("data_origin") or "")})

    audit_df = pd.DataFrame(audited_rows)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    audit_df.to_csv(out_csv, index=False)

    from ml.knowledge_engineering.source_lineage import build_source_lineage_rows
    lin_df = pd.DataFrame(build_source_lineage_rows(lineage_inputs))
    pq.write_table(pa.Table.from_pandas(lin_df, preserve_index=False), out_lineage_parquet)

    pat_df = pd.DataFrame(sorted(pat_details.values(), key=lambda x: -x["case_count"]))
    pq.write_table(pa.Table.from_pandas(pat_df, preserve_index=False), out_patient_registry_parquet)

    return {
        "total_canonical_sources": len(audit_df),
        "suitability_counts": audit_df["reasoning_suitability"].value_counts().to_dict(),
        "evidence_origin_counts": audit_df["evidence_origin"].value_counts().to_dict(),
        "license_profile_counts": audit_df["license_profile"].value_counts().to_dict(),
        "patient_sources_integrated": len(pat_df),
        "patient_sources_supervised_usable": int(pat_df["usable_for_supervised_dx"].sum()),
    }
