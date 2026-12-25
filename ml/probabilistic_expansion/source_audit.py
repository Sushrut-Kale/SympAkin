"""Stages 6 & 8: Complete Patient Source Audit, Case Reconciliation, Compatibility & Task Specs (Sections 13, 14, 16, 17)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from ml.probabilistic_expansion.configuration import connect_bounded_duckdb, load_v5_0_c_config
from ml.probabilistic_expansion.schemas import PredictionTaskSpec, PriorSemanticsType


def audit_all_patient_sources(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Reconcile raw rows, unique patients, encounters, diagnosis certainty & evidence availability for all 22 sources."""
    c = cfg or load_v5_0_c_config()
    mdr = Path(c["mdr_dir"])
    v5a = Path(c["v5_0_a_dir"])
    qpd = pd.read_parquet(v5a / "patient_cases" / "patient_dataset_qualification.parquet")
    q_lookup = {str(r["source_dataset_id"]): r for r in qpd.to_dict("records")}

    con = connect_bounded_duckdb(c)
    source_rows: list[dict[str, Any]] = []
    tot_qualified_6 = 0

    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        pp = (mdr / "05_integrated" / tier / "patients.parquet").as_posix()
        pe = (mdr / "05_integrated" / tier / "patient_evidence.parquet").as_posix()
        ddx_p = (mdr / "05_integrated" / tier / "differential_diagnoses.parquet").as_posix()

        pats = con.execute(
            f"""
            SELECT source_dataset_id, MAX(data_origin) orig, MAX(diagnosis_status) dx_stat,
                   COUNT(*) raw_rows, COUNT(DISTINCT original_patient_id) uniq_pats,
                   COUNT(DISTINCT encounter_id) uniq_enc,
                   COUNT(diagnosis_id) labeled_dx, COUNT(DISTINCT diagnosis_id) uniq_dx,
                   COUNT(age) age_n, COUNT(sex) sex_n, COUNT(vital_signs) vit_n,
                   MAX(permitted_usage) lic
            FROM read_parquet('{pp}') GROUP BY 1 ORDER BY raw_rows DESC
            """
        ).fetchall()
        evs = {
            str(r[0]): {"ev_rows": int(r[1]), "pos_rows": int(r[2]), "neg_rows": int(r[3]), "unk_rows": int(r[4]), "cases_with_ev": int(r[5])}
            for r in con.execute(
                f"""
                SELECT source_dataset_id, COUNT(*),
                       SUM(CASE WHEN presence_status='PRESENT' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN presence_status='ABSENT' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN presence_status IN ('UNKNOWN','UNCERTAIN') THEN 1 ELSE 0 END),
                       COUNT(DISTINCT patient_id)
                FROM read_parquet('{pe}') GROUP BY 1
                """
            ).fetchall() if r[0]
        }
        # Labeled AND with usable evidence
        both_ev_dx = {
            str(r[0]): int(r[1])
            for r in con.execute(
                f"""
                SELECT p.source_dataset_id, COUNT(DISTINCT p.patient_id)
                FROM read_parquet('{pp}') p
                JOIN (SELECT DISTINCT patient_id FROM read_parquet('{pe}')) e ON p.patient_id = e.patient_id
                WHERE p.diagnosis_id IS NOT NULL GROUP BY 1
                """
            ).fetchall()
        }
        diffs = {}
        if Path(ddx_p).exists():
            diffs = {str(r[0]): int(r[1]) for r in con.execute(f"SELECT source_dataset_id, COUNT(*) FROM read_parquet('{ddx_p}') GROUP BY 1").fetchall()}

        for r in pats:
            sid = str(r[0])
            ev = evs.get(sid, {"ev_rows": 0, "pos_rows": 0, "neg_rows": 0, "unk_rows": 0, "cases_with_ev": 0})
            raw_rows, uniq_pats, uniq_enc, labeled_dx, uniq_dx = int(r[3]), int(r[4]), int(r[5]), int(r[6]), int(r[7])
            usable_ev_dx = both_ev_dx.get(sid, 0)
            no_obs = max(0, raw_rows - ev["cases_with_ev"])
            dx_stat = str(r[2] or "")

            if sid == "ddxplus":
                tot_qualified_6 += raw_rows
                role = "SYNTHETIC_CLOSED_SET_MULTICLASS"
                setting = "Simulated Canadian primary/ED (49 pathologies)"
                confirmed = False
            elif sid == "nhamcs":
                tot_qualified_6 += raw_rows
                role = "SOURCE_SPECIFIC_REAL_ED_CLASSIFIER"
                setting = "US CDC NHAMCS Emergency Department 2021"
                confirmed = False
            elif sid == "namcs":
                tot_qualified_6 += raw_rows
                role = "SOURCE_SPECIFIC_AMBULATORY_OR_CONFOUNDING_AUDIT"
                setting = "US CDC NAMCS Ambulatory 2019"
                confirmed = False
            elif sid == "phenopacket_store":
                tot_qualified_6 += raw_rows
                role = "POSITIVE_ONLY_CONDITIONAL_PHENOTYPE"
                setting = "Curated rare genetic published case reports (883 OMIM)"
                confirmed = True
            elif sid == "mddial":
                tot_qualified_6 += raw_rows
                role = "BLOCKED_SMALL_SAMPLE_RESEARCH_ONLY"
                setting = "Simulated Chinese/English dialogue benchmark (12 MONDO)"
                confirmed = False
            elif sid == "mimic_iv_ed_demo":
                tot_qualified_6 += raw_rows
                role = "BLOCKED_INSUFFICIENT_PATIENTS_64"
                setting = "Real US ED billing demo (64 unique patients, 222 encounters)"
                confirmed = False
            elif sid == "scin":
                role = "BLOCKED_DIFFERENTIAL_NOT_CONFIRMED_TRUTH"
                setting = "Crowdsourced tele-dermatologist differential"
                confirmed = False
            elif tier == "unverified_quarantine":
                role = "EXCLUDED_LICENSE_QUARANTINE"
                setting = "Quarantined non-permissive or unverified provenance"
                confirmed = False
            else:
                role = "NON_DIAGNOSTIC_OR_NO_EVIDENCE_FEATURES"
                setting = "Survey / narrative text / tabular without harmonized evidence"
                confirmed = False

            source_rows.append({
                "source_dataset_id": sid,
                "license_profile": tier,
                "permitted_usage": str(r[11]),
                "data_origin": str(r[1]),
                "clinical_setting": setting,
                "diagnosis_status": dx_stat,
                "confirmed_clinical_ground_truth": confirmed,
                "raw_rows": raw_rows,
                "unique_patients": uniq_pats,
                "unique_encounters": uniq_enc,
                "cases_with_diagnosis_label": labeled_dx,
                "cases_with_usable_evidence": ev["cases_with_ev"],
                "cases_with_dx_and_evidence": usable_ev_dx,
                "cases_without_observations": no_obs,
                "distinct_raw_diagnoses": uniq_dx,
                "evidence_rows": ev["ev_rows"],
                "positive_evidence_rows": ev["pos_rows"],
                "explicit_negative_evidence_rows": ev["neg_rows"],
                "unknown_uncertain_evidence_rows": ev["unk_rows"],
                "differential_rows": diffs.get(sid, 0),
                "has_age": int(r[8]) > 0,
                "has_sex": int(r[9]) > 0,
                "has_vitals": int(r[10]) > 0,
                "v5_0_c_task_role": role,
                "excluded_by_license": tier == "unverified_quarantine",
                "v5_0_a_usable_flag": bool(q_lookup.get(sid, {}).get("usable_for_supervised_training", False)),
            })
    con.close()

    # Build explicit source compatibility matrix (Section 16)
    compat_pairs = [
        ("ddxplus", "nhamcs", "INCOMPATIBLE", "Synthetic 49 Canadian simulator (E_* truth) vs real US ED ICD10 billing & coarse NAMCS_RFV complaints."),
        ("ddxplus", "namcs", "INCOMPATIBLE", "Synthetic acute/primary 49 simulator vs real ambulatory preventive/chronic Z00/I10/E119 visits."),
        ("ddxplus", "phenopacket_store", "INCOMPATIBLE", "Closed-set 49 synthetic pathologies vs positive-only 883 OMIM Mendelian genetic case reports."),
        ("ddxplus", "mddial", "INCOMPATIBLE", "Unrestricted CC-BY 4.0 synthetic benchmark vs research_only unverified license small simulated dialogues."),
        ("nhamcs", "namcs", "COMPATIBLE_WITH_RESTRICTIONS", "Share 536 NAMCS_RFV symptom codes & ICD10 targets, but differ sharply in ED acute vs ambulatory case mix (domain confounding test required; keep models separate)."),
        ("nhamcs", "phenopacket_store", "INCOMPATIBLE", "All-comer acute ED ICD10 encounters vs positive-only Mendelian genetic OMIM case reports (incompatible comparator population & HPO vs RFV features)."),
        ("nhamcs", "mimic_iv_ed_demo", "INCOMPATIBLE", "Public unrestricted ED survey (RFV codes) vs ODbL-1.0 research_only demo with only 64 unique patients."),
        ("phenopacket_store", "mddial", "INCOMPATIBLE", "Curated OMIM case series (license OPEN_BSD_3) vs research_only simulated dialogues (license unverified)."),
    ]
    compat_rows = [
        {"source_a": a, "source_b": b, "compatibility_status": st, "justification": why}
        for a, b, st, why in compat_pairs
    ]

    return {
        "source_audit": source_rows,
        "compatibility_matrix": compat_rows,
        "reconciled_v5_0_a_6_source_raw_sum": tot_qualified_6,
        "unrestricted_qualified_raw_sum": sum(r["raw_rows"] for r in source_rows if r["license_profile"] == "unrestricted"),
        "quarantine_excluded_raw_sum": sum(r["raw_rows"] for r in source_rows if r["excluded_by_license"]),
    }


def build_prediction_task_registry(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Define explicit Section 17 prediction tasks cleanly separating classifiers, binary tasks & positive-only phenotype estimation."""
    c = cfg or load_v5_0_c_config()
    tasks = [
        PredictionTaskSpec(
            task_id="TASK_DDXPLUS_49_CLOSED_SET",
            target_variable="49 DDXPlus pathology classes (official class IDs preserved)",
            eligible_population="Synthetic patients inside official DDXPlus 49-pathology simulator",
            input_observations=["223 E_* evidence items (B/C/M parent-gated)", "age_bucket", "sex"],
            prediction_time="Sequential clinical intake / post-confirmation of observed answers",
            outcome_definition="Synthetic simulator ground-truth pathology label",
            comparator_population="All 48 competing DDXPlus pathologies within simulator cohort",
            class_count=49,
            class_ids=[f"CLASS_{i}" for i in range(49)],
            exclusion_criteria=["Unconfirmed free-text spans", "OOD diseases outside 49 pathologies"],
            missingness_policy="Six-state missingness preserved; UNASKED/UNKNOWN contribute zero negative log-likelihood",
            score_interpretation="Closed-set synthetic benchmark probability calibrated on validation-isolated calibration slice; NOT general clinical disease prevalence.",
            prior_semantics=PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR,
            license_profile="unrestricted",
            intended_research_use="Synthetic adaptive questioning & mixed-evidence probabilistic methodology benchmark",
            status="TRAINABLE_AND_BENCHMARKABLE",
        ).model_dump(),
        PredictionTaskSpec(
            task_id="TASK_NHAMCS_ED_FREQUENT_14",
            target_variable="13 non-RSTZ frequent clinical ICD10 classes (>=100 ED encounters) + OTHER_ED_DIAGNOSIS comparator",
            eligible_population="US CDC NHAMCS Emergency Department 2021 visits with pre-diagnosis intake complaints",
            input_observations=["NAMCS_RFV:* reason-for-visit symptom codes", "CLINICAL:PAIN_SCORE", "age_bucket", "sex", "pre-discharge vital bins + missingness flags"],
            prediction_time="ED intake / triage vitals + reason-for-visit presentation (triage_label, discharge diagnosis excluded)",
            outcome_definition="Recorded NHAMCS ED ICD10 clinical encounter code (billing/administrative origin, not clinician adjudication)",
            comparator_population="OTHER_ED_DIAGNOSIS across remaining NHAMCS ED encounters",
            class_count=14,
            class_ids=["ICD10CM:U071", "ICD10:M255", "ICD10CM:J069", "ICD10CM:N390", "ICD10:M796", "ICD10CM:B349", "ICD10CM:I10", "ICD10:F101", "ICD10:K590", "ICD10:M545", "ICD10:L031", "ICD10CM:K529", "ICD10CM:J029", "OTHER_ED_DIAGNOSIS"],
            exclusion_criteria=["R* symptom-only billing codes as target", "S*/T* injury/trauma targets", "Z* administrative codes", "Post-diagnosis discharge codes & triage_label"],
            missingness_policy="Unrecorded pain score & vitals tracked explicitly via MISSING masks; absent NAMCS_RFV never imputed negative without code",
            score_interpretation="NHAMCS 2021 ED encounter conditional ICD score (reflects ED case mix & billing coding, NOT calibrated outpatient diagnostic truth).",
            prior_semantics=PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY,
            license_profile="unrestricted",
            intended_research_use="Source-specific real clinical ED frequent-condition classification & calibration research",
            status="TRAINABLE_WITH_BILLING_LIMITATIONS",
        ).model_dump(),
        PredictionTaskSpec(
            task_id="TASK_NAMCS_AMBULATORY_4",
            target_variable="3 non-RSTZ frequent ambulatory ICD10 classes (>=100 visits: I10, E119, F329) + OTHER_AMB_DIAGNOSIS",
            eligible_population="US CDC NAMCS Ambulatory Care 2019 visits",
            input_observations=["NAMCS_RFV:* reason-for-visit codes", "age_bucket", "sex", "available clinic vitals + missingness masks"],
            prediction_time="Ambulatory visit intake before physician ICD coding",
            outcome_definition="Recorded ambulatory ICD10 encounter code (mostly chronic disease follow-up)",
            comparator_population="OTHER_AMB_DIAGNOSIS across remaining NAMCS ambulatory encounters",
            class_count=4,
            class_ids=["ICD10CM:I10", "ICD10CM:E119", "ICD10CM:F329", "OTHER_AMB_DIAGNOSIS"],
            exclusion_criteria=["Z00* routine health exam codes", "nhamcs ED encounters (kept separate due to domain confounding)"],
            missingness_policy="Missing vital signs encoded cleanly with train-fitted indicators",
            score_interpretation="Ambulatory encounter conditional frequency score; reflects chronic visit reason-for-visit coding rather than acute differential diagnosis.",
            prior_semantics=PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY,
            license_profile="unrestricted",
            intended_research_use="Domain-confounding audit & ambulatory baseline comparator",
            status="TRAINABLE_DOMAIN_COMPARATOR",
        ).model_dump(),
        PredictionTaskSpec(
            task_id="TASK_PHENOPACKET_CONDITIONAL_PHENOTYPE",
            target_variable="Conditional phenotype vector P(HP_j = PRESENT | OMIM_d, HP_j observed) across 40 OMIM rare diseases (>=50 cases)",
            eligible_population="Published Mendelian genetic case reports inside phenopacket_store",
            input_observations=["Observed PRESENT and explicit ABSENT HPO terms per OMIM case report"],
            prediction_time="Literature case-report retrospective phenotype extraction",
            outcome_definition="Clinician-curated OMIM diagnosis per case report; NO general non-disease comparator population",
            comparator_population="NONE (Positive-only case series; P(disease | symptoms) mathematically blocked)",
            class_count=40,
            class_ids=[],
            exclusion_criteria=["Blocked from P(d|x) discriminative diagnosis classification", "OMIM classes < 50 curated cases"],
            missingness_policy="Denominator strictly equals n_present + n_absent observed cases per HPO term (never treating unmentioned HPO terms as ABSENT)",
            score_interpretation="Conditional symptom frequency among published genetic case reports with Wilson 95% CIs; NOT diagnostic probability.",
            prior_semantics=PriorSemanticsType.CASE_SERIES_ASCERTAINMENT_NOT_PRIOR,
            license_profile="unrestricted",
            intended_research_use="Empirical HPO frequency parameter estimation & uncertainty bounds for positive-only rare diseases",
            status="CONDITIONAL_FEATURE_ESTIMATION_ONLY",
        ).model_dump(),
        PredictionTaskSpec(
            task_id="TASK_MDDIAL_AND_MIMIC_BLOCKED",
            target_variable="Blocked supervised multi-class training tasks",
            eligible_population="mddial (45 max train cases/class, unverified license) & mimic_iv_ed_demo (64 unique patients)",
            input_observations=["Insufficient labeled training volume / institutional clustering"],
            prediction_time="N/A",
            outcome_definition="Insufficient sample size (<50 train cases per class) & unverified license for mddial",
            comparator_population="N/A",
            class_count=0,
            class_ids=[],
            exclusion_criteria=["All unverified_quarantine sources", "<50 labeled train cases per class"],
            missingness_policy="Preserved without synthetic augmentation",
            score_interpretation="HONESTLY BLOCKED — no classifier trained.",
            prior_semantics=PriorSemanticsType.RESEARCH_UNIFORM_ASSUMPTION,
            license_profile="research_only",
            intended_research_use="Blocked training documentation",
            status="BLOCKED_INSUFFICIENT_DATA",
        ).model_dump(),
    ]
    return tasks
