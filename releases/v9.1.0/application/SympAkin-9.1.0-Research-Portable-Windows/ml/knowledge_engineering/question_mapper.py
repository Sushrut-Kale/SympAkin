"""Stages 15 & 34-36: Question Bank Reconciliation, Answerability Audit & Canonical Evidence Mapping."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb

LAB_Q_RE = re.compile(r"\b(?:blood test|lab|hemoglobin|wbc|platelet|creatinine|glucose|a1c|troponin|d-dimer|electrolyte|biopsy|culture)\b", re.IGNORECASE)
IMAGING_Q_RE = re.compile(r"\b(?:x-ray|xray|ct scan|mri|ultrasound|echocardiogram|ekg|ecg|endoscopy|colonoscopy|radiograph)\b", re.IGNORECASE)
CLINICIAN_Q_RE = re.compile(r"\b(?:auscultation|babinski|murmur on exam|palpation tenderness|physical exam|reflex|fundoscop)\b", re.IGNORECASE)
RECORD_Q_RE = re.compile(r"\b(?:icd|discharge summary|hospital admission code|cpt code)\b", re.IGNORECASE)


def classify_question_answerability(q_text: str, q_type: str | None) -> str:
    """Distinguish patient-answerable questions from clinician/lab/imaging/record-dependent questions (Section 35)."""
    txt = str(q_text or "")
    if RECORD_Q_RE.search(txt):
        return "REQUIRES_MEDICAL_RECORDS"
    if LAB_Q_RE.search(txt):
        return "LAB_DEPENDENT_FINDING"
    if IMAGING_Q_RE.search(txt):
        return "IMAGING_DEPENDENT_FINDING"
    if CLINICIAN_Q_RE.search(txt):
        return "CLINICIAN_OBSERVED_FINDING"
    if str(q_type or "") in ("Other clinically relevant questions",) and len(txt.strip()) < 6:
        return "UNSUPPORTED_QUESTION"
    return "PATIENT_ANSWERABLE"


def build_question_mappings(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Reconcile the 33,509 patient-facing question bank & link questions cleanly to canonical evidence and cohorts."""
    mdr = ROOT / "medical_data_repository"
    qb_path = mdr / "05_integrated" / "adaptive_questioning_research" / "patient_facing_questions_all_research.parquet"
    can_sym = pd.read_parquet(out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet", columns=["canonical_symptom_id", "preferred_name", "ddxplus_evidence_ids", "hpo_ids", "evidence_type", "license_profile"])
    sym_raw_map = pd.read_parquet(out_dir / "canonical_symptoms" / "raw_to_canonical_symptom_map.parquet", columns=["raw_symptom_id", "canonical_symptom_id"])
    rel_df = pd.read_parquet(out_dir / "relationships" / "disease_symptom_relationships.parquet", columns=["canonical_disease_id", "canonical_symptom_id", "evidence_origin"])

    # Fast symptom lookup by DDXPlus E_* ID, raw ID, HPO, and exact lowercase preferred name
    sym_lookup: dict[str, str] = {}
    for k, v in zip(sym_raw_map["raw_symptom_id"], sym_raw_map["canonical_symptom_id"]):
        if k:
            sym_lookup[str(k)] = str(v)
    name_lookup: dict[str, str] = {}
    for rec in can_sym.to_dict("records"):
        csid = rec["canonical_symptom_id"]
        if rec.get("ddxplus_evidence_ids"):
            for e in str(rec["ddxplus_evidence_ids"]).split("|"):
                sym_lookup[e] = csid
        if rec.get("hpo_ids"):
            for h in str(rec["hpo_ids"]).split("|"):
                sym_lookup[h] = csid
        nm = str(rec.get("preferred_name") or "").strip().lower()
        if nm and nm not in name_lookup:
            name_lookup[nm] = csid

    # Symptom -> disease coverage counts & origin readiness
    sym_dis_groups = rel_df[rel_df["canonical_symptom_id"].notna() & rel_df["canonical_disease_id"].notna()].groupby("canonical_symptom_id")
    sym_dis_map: dict[str, list[str]] = {k: sorted(g["canonical_disease_id"].unique().tolist()) for k, g in sym_dis_groups}

    con = connect_bounded_duckdb(cfg)
    qb_df = con.execute(f"SELECT * FROM read_parquet('{qb_path.as_posix()}')").fetch_df()
    # Also inspect raw core question bank counts
    core_q_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(mdr/'05_integrated/research_ready_core/questions.parquet').as_posix()}')").fetchone()[0])
    excl_q_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(mdr/'05_integrated/adaptive_questioning_research/excluded_non_patient_facing_questions.parquet').as_posix()}')").fetchone()[0])
    con.close()

    q_rows: list[dict[str, Any]] = []
    qe_rows: list[dict[str, Any]] = []
    seen_q_texts: set[str] = set()
    dup_q = 0

    for rec in qb_df.to_dict("records"):
        qid = str(rec["question_id"])
        norm_q = str(rec.get("normalized_question") or rec.get("original_question") or "").strip()
        nlow = norm_q.lower()
        is_dup = nlow in seen_q_texts
        if is_dup:
            dup_q += 1
        seen_q_texts.add(nlow)

        assoc_raw = str(rec.get("associated_symptom_id") or "").strip()
        src = str(rec.get("source_dataset") or "").lower()
        csid = sym_lookup.get(assoc_raw)
        if not csid and assoc_raw.startswith("E_"):
            csid = sym_lookup.get(assoc_raw)
        if not csid:
            # Conservative exact phrase match ONLY if full normalized question or target symptom matches known preferred symptom
            target_ev = str(rec.get("target_clinical_evidence") or "").strip().lower()
            if target_ev in name_lookup:
                csid = name_lookup[target_ev]

        ans_cat = classify_question_answerability(norm_q, rec.get("question_type"))
        covered_diseases = sym_dis_map.get(csid, []) if csid else []
        is_ddx = (src == "ddxplus") or (assoc_raw.startswith("E_"))
        lic = str(rec.get("license_tier") or "research_only")

        q_rows.append({
            "question_id": qid,
            "normalized_question": norm_q,
            "original_question": str(rec.get("original_question") or ""),
            "language": str(rec.get("language") or "en"),
            "question_type": str(rec.get("question_type") or ""),
            "answer_type": str(rec.get("answer_type") or "FREE_TEXT"),
            "permitted_answer_options": str(rec.get("permitted_answer_options") or ""),
            "prerequisite_evidence": str(rec.get("prerequisite_evidence") or ""),
            "answerability_class": ans_cat,
            "canonical_symptom_id": csid,
            "associated_symptom_id_raw": assoc_raw or None,
            "is_ddxplus_validated_q": is_ddx,
            "disease_coverage_count": len(covered_diseases),
            "supports_bayesian_eig_now": bool(is_ddx),
            "future_selection_method": "BAYESIAN_EIG_DDXPLUS" if is_ddx else ("ASSOCIATION_INFO_GAIN_CANDIDATE" if csid else "TEMPLATE_ONLY_UNMAPPED"),
            "is_duplicate_text": is_dup,
            "source_dataset": src,
            "question_origin": str(rec.get("question_origin") or ""),
            "clinical_validation_status": str(rec.get("clinical_validation_status") or ""),
            "license_profile": lic,
        })

        if csid and covered_diseases:
            # Cap inline cross-product mapping per question cleanly at top 250 linked diseases to prevent bloat
            for cdid in covered_diseases[:250]:
                qe_rows.append({
                    "mapping_id": f"QEM_{hashlib.sha1(f'{qid}|{cdid}|{csid}'.encode()).hexdigest()[:14]}",
                    "question_id": qid,
                    "canonical_disease_id": cdid,
                    "canonical_symptom_id": csid,
                    "license_profile": lic,
                    "source_dataset": src,
                })

    q_df = pd.DataFrame(q_rows)
    qe_df = pd.DataFrame(qe_rows) if qe_rows else pd.DataFrame(columns=["mapping_id", "question_id", "canonical_disease_id", "canonical_symptom_id", "license_profile", "source_dataset"])

    pq.write_table(pa.Table.from_pandas(q_df, preserve_index=False), out_dir / "question_mappings" / "expanded_question_registry.parquet")
    pq.write_table(pa.Table.from_pandas(qe_df, preserve_index=False), out_dir / "question_mappings" / "question_evidence_mappings.parquet")

    # Separate unrestricted export
    (out_dir / "question_mappings" / "unrestricted").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(q_df[q_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "question_mappings" / "unrestricted" / "expanded_question_registry.parquet")

    # Update question_coverage in disease_coverage_registry.parquet now that question mappings exist
    cov_p = out_dir / "eligibility" / "disease_coverage_registry.parquet"
    if cov_p.exists() and len(qe_df):
        cov_df = pd.read_parquet(cov_p)
        qcnt = qe_df.groupby("canonical_disease_id")["question_id"].nunique().to_dict()
        cov_df["question_coverage"] = cov_df["canonical_disease_id"].map(lambda x: int(qcnt.get(x, 0)))
        pq.write_table(pa.Table.from_pandas(cov_df, preserve_index=False), cov_p)
        pq.write_table(pa.Table.from_pandas(cov_df[cov_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "eligibility" / "unrestricted" / "disease_coverage_registry.parquet")

    return {
        "core_questions_raw_total": core_q_cnt,
        "excluded_non_patient_facing_questions": excl_q_cnt,
        "patient_facing_questions_audited": len(q_df),
        "duplicate_normalized_questions": dup_q,
        "linked_to_canonical_symptom": int(q_df["canonical_symptom_id"].notna().sum()),
        "question_evidence_disease_mappings": len(qe_df),
        "diseases_with_mapped_questions": int(qe_df["canonical_disease_id"].nunique()) if len(qe_df) else 0,
        "answerability_breakdown": q_df["answerability_class"].value_counts().to_dict(),
        "question_type_breakdown": q_df["question_type"].value_counts().to_dict(),
        "ddxplus_validated_questions": int(q_df["is_ddxplus_validated_q"].sum()),
    }
