"""Task 6 & Task 7: Negative evidence semantics audit and disease-level research eligibility profiles."""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
EXT_DIR = REPO_ROOT / "03_extracted"
INT_DIR = REPO_ROOT / "05_integrated"
CORE_DIR = INT_DIR / "research_ready_core"
Q_DIR = REPO_ROOT / "06_quality_reports" / "schema_validation"
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "normalization"))

ELIGIBILITY_SCHEMA = pa.schema(
    [
        ("disease_id", pa.string()),
        ("canonical_name", pa.string()),
        ("number_of_associated_symptoms", pa.int64()),
        ("number_of_independent_sources", pa.int64()),
        ("number_of_conditional_symptom_probabilities", pa.int64()),
        ("number_of_frequency_bands", pa.int64()),
        ("number_of_explicit_exclusion_relationships", pa.int64()),
        ("number_of_linked_patient_facing_questions", pa.int64()),
        ("number_of_patient_cases", pa.int64()),
        ("number_of_confirmed_diagnoses", pa.int64()),
        ("number_of_synthetic_cases", pa.int64()),
        ("number_of_real_clinical_cases", pa.int64()),
        ("number_of_relevant_risk_factors", pa.int64()),
        ("has_demographic_information", pa.bool_()),
        ("has_prevalence_information", pa.bool_()),
        ("has_triage_evidence", pa.bool_()),
        ("mapping_confidence", pa.float64()),
        ("licensing_eligibility", pa.string()),
        ("research_tier", pa.string()),
        ("clinical_evidence_limitations", pa.string()),
    ]
)

DATASET_PRESENCE_SEMANTICS = {
    "ddxplus": {
        "documented_policy": "Sparse positive/multi-choice encoding with simulator default_value=0 for binary evidences (208/223). Unlisted evidences mean simulator default (typically 0/absent), NOT independently asked/observed real clinical negation; our ETL preserves listed evidences only and never fabricates unlisted rows as patient-reported ABSENT.",
        "PRESENT": "Explicitly listed evidence code in patient EVIDENCES array (or binary pathology antecedent=1).",
        "ABSENT": "Not materialized from default_value=0 to prevent synthetic default conflation with observed clinical negation.",
        "UNKNOWN": "Not explicitly encoded.",
        "UNCERTAIN": "Not explicitly encoded.",
        "NOT_ASKED": "Implicit in unmentioned features outside active questioning trajectory.",
        "NOT_APPLICABLE": "Categorical/multi-choice defaults (V_123 = Nowhere/NA).",
    },
    "phenopacket_store": {
        "documented_policy": "Clinician-curated GA4GH Phenopacket case reports with explicit excluded=true/false boolean.",
        "PRESENT": "phenotypicFeature with excluded=false (confirmed observed clinical feature).",
        "ABSENT": "phenotypicFeature with excluded=true (confirmed pertinent negative observation).",
        "UNKNOWN": "Unobserved feature not recorded in case report.",
        "UNCERTAIN": "Not applicable unless annotated.",
        "NOT_ASKED": "Unrecorded features treated as unexamined, never converted to ABSENT.",
        "NOT_APPLICABLE": "N/A.",
    },
    "scin": {
        "documented_policy": "Dermatology survey intake checkboxes where YES=PRESENT and NO=ABSENT when recorded on answered field.",
        "PRESENT": "Checkbox/dropdown explicitly selected 'YES' by participant.",
        "ABSENT": "Explicitly marked 'NO' or 0 on answered survey item (e.g. fever/chills question answered No).",
        "UNKNOWN": "Missing/blank participant response (preserved as UNKNOWN or omitted, never converted to ABSENT).",
        "UNCERTAIN": "Participant 'Not sure' response where present.",
        "NOT_ASKED": "Unanswered conditional questions.",
        "NOT_APPLICABLE": "Sex/age-conditional items skipped.",
    },
    "mz_4": {
        "documented_policy": "Real online Chinese medical consultation slots (explicit_inform_slots, implicit_inform_slots) with boolean True/False.",
        "PRESENT": "Slot explicitly True or '1' (patient volunteered or affirmed upon doctor inquiry).",
        "ABSENT": "Slot explicitly False or '0' (patient explicitly denied symptom during dialogue).",
        "UNKNOWN": "Unmentioned symptoms remain absent from slot dictionary (never converted to ABSENT).",
        "UNCERTAIN": "Slot value '2' (patient unsure).",
        "NOT_ASKED": "Unqueried symptoms outside implicit_inform_slots.",
        "NOT_APPLICABLE": "N/A.",
    },
    "mz_10": {
        "documented_policy": "Real online consultation corpus with explicit trinary status '1'=Present, '0'=Absent, '2'=Uncertain.",
        "PRESENT": "exp_sxs / imp_sxs value == '1'.",
        "ABSENT": "exp_sxs / imp_sxs value == '0' (pertinent negative elicited or volunteered).",
        "UNKNOWN": "Not in slot dictionary.",
        "UNCERTAIN": "exp_sxs / imp_sxs value == '2'.",
        "NOT_ASKED": "Symptoms not queried in dialogue.",
        "NOT_APPLICABLE": "N/A.",
    },
    "dxy": {
        "documented_policy": "Online pediatric consultation dataset with boolean True/False slots.",
        "PRESENT": "explicit_inform_slots / implicit_inform_slots value == True.",
        "ABSENT": "explicit_inform_slots / implicit_inform_slots value == False.",
        "UNKNOWN": "Unrecorded slots.",
        "UNCERTAIN": "N/A.",
        "NOT_ASKED": "Unqueried symptoms.",
        "NOT_APPLICABLE": "N/A.",
    },
    "mddial": {
        "documented_policy": "Simulated symptom dialogue parsed from patient Yes/No replies to doctor symptom inquiry turns.",
        "PRESENT": "Patient turn explicitly affirming ('Yes...').",
        "ABSENT": "Patient turn explicitly denying ('No...').",
        "UNKNOWN": "Unasked symptoms or ambiguous turn.",
        "UNCERTAIN": "Non-binary ambiguous reply.",
        "NOT_ASKED": "Symptom not queried by doctor agent.",
        "NOT_APPLICABLE": "N/A.",
    },
    "nhanes": {
        "documented_policy": "CDC NHANES MCQ_L questionnaire: 1=Yes -> PRESENT, 2=No -> ABSENT, 7=Refused/9=Don't know -> UNKNOWN, NaN/skip -> omitted.",
        "PRESENT": "MCQ item response == 1.0.",
        "ABSENT": "MCQ item response == 2.0.",
        "UNKNOWN": "MCQ item response in {7.0, 9.0}.",
        "UNCERTAIN": "Don't know coded as UNKNOWN.",
        "NOT_ASKED": "Age/sex skip patterns (NaN omitted, never converted to ABSENT).",
        "NOT_APPLICABLE": "Universe skip patterns.",
    },
    "binary_matrix_kaggle_datasets": {
        "documented_policy": "Applies to dhivyeshrk, kaushil268, sibamsamanta07, sympscan, abhishekgodara: binary matrix 0 indicates unmentioned/inactive column in template, NOT confirmed pertinent negative. ETL imports 1s as PRESENT only and drops 0s.",
        "PRESENT": "Column value == 1 or listed symptom string.",
        "ABSENT": "0 matrix entries NOT treated as ABSENT.",
        "UNKNOWN": "Unlisted symptoms treated as unrecorded/unknown.",
        "UNCERTAIN": "N/A.",
        "NOT_ASKED": "Binary 0 columns treated as unasked/unmentioned.",
        "NOT_APPLICABLE": "N/A.",
    },
}


def run_negative_evidence_audit() -> dict[str, Any]:
    # 1. Inspect DDXPlus release_evidences.json
    ev_files = list((EXT_DIR / "ddxplus").rglob("release_evidences.json"))
    ddx_ev_def = {}
    if ev_files:
        evs = json.loads(ev_files[0].read_text(encoding="utf-8"))
        dt_counts = Counter(v.get("data_type") for v in evs.values())
        ant_counts = Counter(bool(v.get("is_antecedent")) for v in evs.values())
        ddx_ev_def = {
            "total_evidence_definitions": len(evs),
            "by_data_type": dict(dt_counts),
            "by_is_antecedent": {str(k): int(v) for k, v in ant_counts.items()},
            "default_zero_count": sum(1 for v in evs.values() if v.get("default_value") == 0),
        }

    # 2. Aggregate patient_evidence across all tiers by (tier, source_dataset_id, presence_status)
    pat_evi_breakdown: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    pat_totals_by_status: Counter[str] = Counter()
    dis_neg_patient: Counter[str] = Counter()
    sym_neg_patient: Counter[str] = Counter()

    # Map encounter_id -> diagnosis_id per tier to attribute patient negative evidence per disease
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        p_path = INT_DIR / tier / "patients.parquet"
        e_path = INT_DIR / tier / "patient_evidence.parquet"
        if not e_path.exists():
            continue
        enc_to_dis: dict[str, str] = {}
        if p_path.exists():
            pf_p = pq.ParquetFile(p_path)
            for b in pf_p.iter_batches(batch_size=300_000, columns=["encounter_id", "diagnosis_id"]):
                pdf = b.to_pandas().dropna(subset=["diagnosis_id"])
                for eid, did in zip(pdf["encounter_id"], pdf["diagnosis_id"]):
                    enc_to_dis[str(eid)] = str(did)

        pf_e = pq.ParquetFile(e_path)
        for b in pf_e.iter_batches(batch_size=500_000, columns=["source_dataset_id", "presence_status", "encounter_id", "symptom_id"]):
            edf = b.to_pandas()
            grp = edf.groupby(["source_dataset_id", "presence_status"]).size()
            for (did, st), cnt in grp.items():
                pat_evi_breakdown[tier][str(did)][str(st)] += int(cnt)
                pat_totals_by_status[str(st)] += int(cnt)

            neg = edf[edf["presence_status"] == "ABSENT"]
            if not neg.empty:
                for sid, cnt in neg["symptom_id"].value_counts().items():
                    sym_neg_patient[str(sid)] += int(cnt)
                if enc_to_dis:
                    mapped_d = neg["encounter_id"].map(enc_to_dis).dropna()
                    for dis_id, cnt in mapped_d.value_counts().items():
                        dis_neg_patient[str(dis_id)] += int(cnt)

    # 3. Aggregate KB-level excluded phenotypes separately!
    kb_excl_breakdown: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    kb_excl_total = 0
    dis_neg_kb: Counter[str] = Counter()
    sym_neg_kb: Counter[str] = Counter()

    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        r_path = INT_DIR / tier / "disease_symptom_relations.parquet"
        if not r_path.exists():
            continue
        pf_r = pq.ParquetFile(r_path)
        for b in pf_r.iter_batches(batch_size=300_000, columns=["source_dataset_id", "relationship_type", "symptom_presence_status", "disease_id", "symptom_id"]):
            rdf = b.to_pandas()
            excl = rdf[(rdf["symptom_presence_status"] == "ABSENT") | (rdf["relationship_type"] == "EXCLUDED_PHENOTYPE")]
            if not excl.empty:
                kb_excl_total += len(excl)
                for did, cnt in excl["source_dataset_id"].value_counts().items():
                    kb_excl_breakdown[tier][str(did)] += int(cnt)
                for dis_id, cnt in excl["disease_id"].value_counts().items():
                    dis_neg_kb[str(dis_id)] += int(cnt)
                for sym_id, cnt in excl["symptom_id"].value_counts().items():
                    sym_neg_kb[str(sym_id)] += int(cnt)

    # Write disease-level & symptom-level negative evidence coverage Parquets
    all_dis = set(dis_neg_patient.keys()) | set(dis_neg_kb.keys())
    dis_cov_rows = [
        {
            "disease_id": d,
            "patient_absent_observations": int(dis_neg_patient.get(d, 0)),
            "kb_excluded_relations": int(dis_neg_kb.get(d, 0)),
            "total_negative_evidence": int(dis_neg_patient.get(d, 0) + dis_neg_kb.get(d, 0)),
        }
        for d in sorted(all_dis)
    ]
    pd.DataFrame(dis_cov_rows).to_parquet(Q_DIR / "disease_negative_evidence_coverage.parquet", index=False)

    all_sym = set(sym_neg_patient.keys()) | set(sym_neg_kb.keys())
    sym_cov_rows = [
        {
            "symptom_id": s,
            "patient_absent_observations": int(sym_neg_patient.get(s, 0)),
            "kb_excluded_relations": int(sym_neg_kb.get(s, 0)),
            "total_negative_evidence": int(sym_neg_patient.get(s, 0) + sym_neg_kb.get(s, 0)),
        }
        for s in sorted(all_sym)
    ]
    pd.DataFrame(sym_cov_rows).to_parquet(Q_DIR / "symptom_negative_evidence_coverage.parquet", index=False)

    audit = {
        "ddxplus_evidence_schema": ddx_ev_def,
        "patient_evidence_totals_by_presence_status": dict(pat_totals_by_status),
        "patient_evidence_by_tier_dataset_status": {t: {d: dict(s) for d, s in dmap.items()} for t, dmap in pat_evi_breakdown.items()},
        "kb_excluded_relations_total": kb_excl_total,
        "kb_excluded_by_tier_dataset": {t: dict(d) for t, d in kb_excl_breakdown.items()},
        "diseases_with_patient_absent_evidence": len(dis_neg_patient),
        "diseases_with_kb_excluded_relations": len(dis_neg_kb),
        "symptoms_with_patient_absent_evidence": len(sym_neg_patient),
        "symptoms_with_kb_excluded_relations": len(sym_neg_kb),
        "dataset_presence_semantics": DATASET_PRESENCE_SEMANTICS,
    }
    (Q_DIR / "negative_evidence_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit


def build_disease_eligibility_profiles() -> dict[str, Any]:
    CORE_DIR.mkdir(parents=True, exist_ok=True)

    # Load diseases across unrestricted & research_only (plus quarantine flags separately)
    dis_meta: dict[str, dict[str, Any]] = {}
    dis_tiers: dict[str, set[str]] = defaultdict(set)
    for tier in ("unrestricted", "research_only"):
        dp = INT_DIR / tier / "diseases.parquet"
        if not dp.exists():
            continue
        df = pd.read_parquet(dp, columns=["disease_id", "canonical_name", "mapping_confidence", "source_dataset_id"])
        for row in df.itertuples(index=False):
            did = str(row.disease_id)
            dis_tiers[did].add(tier)
            if did not in dis_meta:
                dis_meta[did] = {
                    "canonical_name": row.canonical_name,
                    "mapping_confidence": float(row.mapping_confidence or 0.0),
                }
            else:
                if float(row.mapping_confidence or 0.0) > dis_meta[did]["mapping_confidence"]:
                    dis_meta[did]["mapping_confidence"] = float(row.mapping_confidence or 0.0)

    # Relations per disease across permitted research tiers (unrestricted + research_only)
    syms_by_dis: dict[str, set[str]] = defaultdict(set)
    srcs_by_dis: dict[str, set[str]] = defaultdict(set)
    cond_prob_cnt: Counter[str] = Counter()
    freq_band_cnt: Counter[str] = Counter()
    excl_cnt: Counter[str] = Counter()

    for tier in ("unrestricted", "research_only"):
        rp = INT_DIR / tier / "disease_symptom_relations.parquet"
        if not rp.exists():
            continue
        pf = pq.ParquetFile(rp)
        for b in pf.iter_batches(
            batch_size=300_000,
            columns=[
                "disease_id", "symptom_id", "source_dataset_id",
                "probability_symptom_given_disease", "frequency_category",
                "relationship_type", "symptom_presence_status",
            ],
        ):
            rdf = b.to_pandas()
            for r in rdf.itertuples(index=False):
                d = str(r.disease_id)
                syms_by_dis[d].add(str(r.symptom_id))
                srcs_by_dis[d].add(str(r.source_dataset_id))
                if pd.notna(r.probability_symptom_given_disease):
                    cond_prob_cnt[d] += 1
                if pd.notna(r.frequency_category) and str(r.frequency_category).strip() not in ("", "None"):
                    freq_band_cnt[d] += 1
                if str(r.symptom_presence_status) == "ABSENT" or str(r.relationship_type) == "EXCLUDED_PHENOTYPE":
                    excl_cnt[d] += 1

    # Symptom -> linked patient-facing questions
    q_syms: Counter[str] = Counter()
    aqb_p = INT_DIR / "adaptive_questioning_research" / "patient_facing_questions_all_research.parquet"
    if aqb_p.exists():
        aqb = pd.read_parquet(aqb_p, columns=["associated_symptom_id"])
        for s in aqb["associated_symptom_id"].dropna():
            q_syms[str(s)] += 1

    # Patient cases per disease across unrestricted & research_only
    pat_total: Counter[str] = Counter()
    pat_conf: Counter[str] = Counter()
    pat_synth: Counter[str] = Counter()
    pat_real: Counter[str] = Counter()
    has_demo: set[str] = set()

    for tier in ("unrestricted", "research_only"):
        pp = INT_DIR / tier / "patients.parquet"
        if not pp.exists():
            continue
        pf = pq.ParquetFile(pp)
        for b in pf.iter_batches(
            batch_size=300_000,
            columns=["diagnosis_id", "diagnosis_status", "data_origin", "age", "sex"],
        ):
            pdf = b.to_pandas().dropna(subset=["diagnosis_id"])
            for r in pdf.itertuples(index=False):
                d = str(r.diagnosis_id)
                pat_total[d] += 1
                st = str(r.diagnosis_status or "").upper()
                if "CONFIRMED" in st or "GOLD" in st or "CLINICAL_" in st:
                    pat_conf[d] += 1
                ori = str(r.data_origin or "")
                if ori in ("SYNTHETIC_PROBABILISTIC", "SIMULATED_PATIENT", "LLM_GENERATED"):
                    pat_synth[d] += 1
                elif ori == "REAL_CLINICAL":
                    pat_real[d] += 1
                if pd.notna(r.age) or pd.notna(r.sex):
                    has_demo.add(d)

    # Risk factors, prevalence, triage
    rf_cnt: Counter[str] = Counter()
    prev_dis: set[str] = set()
    tri_dis: set[str] = set()
    for tier in ("unrestricted", "research_only"):
        rf_p = INT_DIR / tier / "risk_factors.parquet"
        if rf_p.exists():
            rf_df = pd.read_parquet(rf_p, columns=["disease_id"]).dropna()
            for d, c in rf_df["disease_id"].value_counts().items():
                rf_cnt[str(d)] += int(c)
        pv_p = INT_DIR / tier / "disease_prevalence.parquet"
        if pv_p.exists():
            pv_df = pd.read_parquet(pv_p, columns=["disease_id"]).dropna()
            prev_dis.update(pv_df["disease_id"].astype(str).tolist())
        tr_p = INT_DIR / tier / "triage_evidence.parquet"
        if tr_p.exists():
            tr_df = pd.read_parquet(tr_p, columns=["disease_id"]).dropna()
            tri_dis.update(tr_df["disease_id"].astype(str).tolist())

    all_disease_ids = sorted(set(dis_meta.keys()) | set(syms_by_dis.keys()))
    rows: list[dict[str, Any]] = []
    tier_counts: Counter[str] = Counter()

    for did in all_disease_ids:
        meta = dis_meta.get(did, {"canonical_name": did, "mapping_confidence": 0.0})
        n_sym = len(syms_by_dis.get(did, ()))
        n_src = len(srcs_by_dis.get(did, ()))
        n_prob = int(cond_prob_cnt.get(did, 0))
        n_freq = int(freq_band_cnt.get(did, 0))
        n_excl = int(excl_cnt.get(did, 0))
        n_q = sum(q_syms.get(s, 0) for s in syms_by_dis.get(did, ()))
        n_pat = int(pat_total.get(did, 0))
        n_conf = int(pat_conf.get(did, 0))
        n_syn = int(pat_synth.get(did, 0))
        n_real = int(pat_real.get(did, 0))
        n_rf = int(rf_cnt.get(did, 0))
        tiers_for_d = dis_tiers.get(did, {"research_only"})
        lic = "unrestricted" if "unrestricted" in tiers_for_d else "research_only"
        conf = float(meta["mapping_confidence"])

        lims = []
        if n_prob == 0:
            lims.append("No P(symptom|disease) conditional probabilities")
        if n_real == 0:
            lims.append("No real clinical patient encounters")
        if n_excl == 0:
            lims.append("No explicit exclusion phenotypes")
        if conf == 0.0 or did.startswith("dis_unres_"):
            lims.append("Unresolved ontology mapping")

        if n_prob >= 3 and n_sym >= 3 and n_src >= 1:
            rtier = "TIER A"
        elif n_sym >= 3 or n_freq >= 3:
            rtier = "TIER B"
        elif n_sym >= 1 or n_rf >= 1 or (did in prev_dis) or (did in tri_dis) or not did.startswith("dis_unres_"):
            rtier = "TIER C"
        else:
            rtier = "TIER D"

        if did.startswith("dis_unres_") and n_sym == 0:
            rtier = "TIER D"

        tier_counts[rtier] += 1
        rows.append(
            {
                "disease_id": did,
                "canonical_name": str(meta["canonical_name"] or did),
                "number_of_associated_symptoms": n_sym,
                "number_of_independent_sources": n_src,
                "number_of_conditional_symptom_probabilities": n_prob,
                "number_of_frequency_bands": n_freq,
                "number_of_explicit_exclusion_relationships": n_excl,
                "number_of_linked_patient_facing_questions": int(n_q),
                "number_of_patient_cases": n_pat,
                "number_of_confirmed_diagnoses": n_conf,
                "number_of_synthetic_cases": n_syn,
                "number_of_real_clinical_cases": n_real,
                "number_of_relevant_risk_factors": n_rf,
                "has_demographic_information": did in has_demo,
                "has_prevalence_information": did in prev_dis,
                "has_triage_evidence": did in tri_dis,
                "mapping_confidence": conf,
                "licensing_eligibility": lic,
                "research_tier": rtier,
                "clinical_evidence_limitations": "; ".join(lims) if lims else "None noted for research tier",
            }
        )

    out_p = CORE_DIR / "disease_research_eligibility.parquet"
    tbl = pa.Table.from_pylist(rows, schema=ELIGIBILITY_SCHEMA)
    pq.write_table(tbl, out_p, compression="snappy")

    summary = {
        "total_diseases_profiled": len(rows),
        "by_research_tier": dict(tier_counts),
        "tier_criteria": {
            "TIER A": "Controlled probabilistic inference experiments (>=3 conditional P(symptom|disease) values and >=3 distinct associated symptoms from >=1 verified research/unrestricted source).",
            "TIER B": "Association-based symptom matching experiments (not Tier A; >=3 distinct associated symptoms or >=3 frequency-band annotations).",
            "TIER C": "Knowledge graph & terminology research only (1-2 symptom relations, risk factors, prevalence, triage link, or resolved standard ontology term without >=3 symptoms).",
            "TIER D": "Insufficient or unresolved evidence (0 symptom relations and unresolved disease entity or isolated label).",
        },
        "output_path": str(out_p),
    }
    (Q_DIR / "disease_eligibility_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    Q_DIR.mkdir(parents=True, exist_ok=True)
    print("[AUDIT] Running Negative Evidence Audit ...", flush=True)
    neg = run_negative_evidence_audit()
    print("  negative totals:", neg["patient_evidence_totals_by_presence_status"], "kb_excluded:", neg["kb_excluded_relations_total"])
    print("[ELIGIBILITY] Building disease_research_eligibility.parquet ...", flush=True)
    el = build_disease_eligibility_profiles()
    print("  eligibility tiers:", el["by_research_tier"])


if __name__ == "__main__":
    main()
