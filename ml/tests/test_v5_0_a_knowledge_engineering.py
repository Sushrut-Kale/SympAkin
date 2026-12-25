"""SYMPAKIN V5.0-A Knowledge Engineering, Canonicalization, License & Quality Validation Tests."""

from __future__ import annotations

import json
import socket
import sys
from pathlib import Path

import pandas as pd

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.knowledge_engineering.disease_registry import TARGET_ELIGIBLE_CLASSES, classify_disease_concept
from ml.knowledge_engineering.license_policy import combine_license_profiles, is_permitted_for_profile
from ml.knowledge_engineering.preflight_and_frozen import run_v41_evidence_parity_audit
from ml.knowledge_engineering.quality_validator import run_v5_0_a_quality_validation
from ml.knowledge_engineering.query_interface import ResearchKBQueryEngine
from ml.knowledge_engineering.symptom_registry import UNSAFE_SYMPTOM_CONFLATION_PAIRS

V5_OUT = ROOT / "medical_data_repository" / "12_reasoning_v5_0_a"


def test_non_disease_concept_classification_guards() -> None:
    assert classify_disease_concept("Diabetes mellitus", None, None, None, None) == "DISEASE_FAMILY"
    assert classify_disease_concept("Type 1 diabetes mellitus", None, None, None, None) == "DISEASE_SUBTYPE"
    assert classify_disease_concept("Type 2 diabetes mellitus", None, None, None, None) == "DISEASE_SUBTYPE"
    assert classify_disease_concept("Bacterial pneumonia", None, None, None, None) == "DISEASE_SUBTYPE"
    assert classify_disease_concept("Migraine", None, None, None, None) == "DISTINCT_DISEASE"
    assert classify_disease_concept("Headache", None, None, None, None) == "SYMPTOM"
    assert classify_disease_concept("Wheezing", None, None, None, None) == "SYMPTOM"
    assert classify_disease_concept("Elevated blood pressure", None, None, None, None) == "CLINICAL_FINDING"
    assert classify_disease_concept("FH Bruxism", "medical_history", None, None, None) == "HISTORICAL_CONDITION"
    assert classify_disease_concept("exposure to air pollution", "medical_history", None, None, None) == "RISK_FACTOR"

    can_dis = pd.read_parquet(V5_OUT / "canonical_diseases" / "canonical_disease_registry.parquet")
    elig = pd.read_parquet(V5_OUT / "eligibility" / "disease_statistical_eligibility.parquet")
    assert len(can_dis) == len(elig)
    # Non-disease classes MUST NOT appear in reasoning target cohorts
    targets = elig[elig["eligibility_tier"].isin(["TIER_A1", "TIER_A2", "TIER_B"])]
    assert set(targets["disease_concept_class"]).issubset(TARGET_ELIGIBLE_CLASSES)


def test_symptom_semantic_distinctions_and_no_conflation() -> None:
    can_sym = pd.read_parquet(V5_OUT / "canonical_symptoms" / "canonical_symptom_registry.parquet")
    lower_names = {str(x).strip().lower(): str(cid) for cid, x in zip(can_sym["canonical_symptom_id"], can_sym["preferred_name"])}
    # Distinct concepts present in registry MUST NOT share a canonical_symptom_id
    for a, b, _ in UNSAFE_SYMPTOM_CONFLATION_PAIRS:
        if a in lower_names and b in lower_names:
            assert lower_names[a] != lower_names[b], f"Unsafe conflation merged {a} and {b}"


def test_license_inheritance_and_quarantine_isolation() -> None:
    assert combine_license_profiles(["unrestricted", "research_only"]) == "research_only"
    assert combine_license_profiles(["unrestricted", "unverified_quarantine"]) == "unverified_quarantine"
    assert is_permitted_for_profile("unrestricted", "unrestricted") is True
    assert is_permitted_for_profile("research_only", "unrestricted") is False

    unres_cov = pd.read_parquet(V5_OUT / "eligibility" / "unrestricted" / "disease_coverage_registry.parquet")
    assert (unres_cov["license_profile"] == "unrestricted").all()
    clean_rels = pd.read_parquet(V5_OUT / "relationships" / "disease_symptom_relationships.parquet", columns=["license_profile"])
    assert (clean_rels["license_profile"] != "unverified_quarantine").all()
    assert (V5_OUT / "quarantine" / "quarantined_disease_symptom_relations.parquet").is_file()


def test_v5_0_a_quality_validation_cohorts_and_review_queues() -> None:
    res = run_v5_0_a_quality_validation(V5_OUT)
    assert res["all_quality_checks_passed"] is True

    c0 = pd.read_parquet(V5_OUT / "cohorts" / "cohort_0_baseline.parquet")
    assert len(c0) == 49
    for qname in ("ambiguous_disease_review_queue.parquet", "ambiguous_symptom_review_queue.parquet", "conflicting_relationship_review_queue.parquet"):
        df_q = pd.read_parquet(V5_OUT / "review_queues" / qname)
        if len(df_q):
            assert (df_q["reviewer_status"] == "PENDING_HUMAN_REVIEW").all()
            assert df_q["reviewer_decision"].isna().all()


def test_identical_evidence_inference_parity_and_offline_query_engine() -> None:
    orig_conn = socket.socket.connect
    outbound = []

    def _guard(self, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound.append(addr)
            raise RuntimeError(f"OUTBOUND_BLOCKED:{addr}")
        return orig_conn(self, addr)

    socket.socket.connect = _guard
    try:
        par = run_v41_evidence_parity_audit(worker_client=None)
        assert par["identical_confirmed_parity_lt_1e_6"] is True
        assert par["identical_confirmed_max_abs_prob_diff"] < 1e-6
        assert par["identical_confirmed_next_question_parity"] == 1.0

        q_eng = ResearchKBQueryEngine(output_dir=V5_OUT, license_profile="unrestricted")
        assert len(q_eng.cohort_membership(0, limit=100)) == 49
        assert len(q_eng.quantitative_availability(10)) >= 1
        assert len(q_eng.eligible_diseases_by_category("Respiratory", limit=20)) >= 1
        assert len(outbound) == 0
    finally:
        socket.socket.connect = orig_conn
