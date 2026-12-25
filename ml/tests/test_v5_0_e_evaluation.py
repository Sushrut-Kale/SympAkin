"""SYMPAKIN V5.0-E Evaluation & Statistical Integrity Regression Tests (Section 46)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.reasoning.capability_registry import discover_engine_capabilities
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from backend.app.reasoning.schemas import ScoreType
from backend.app.reasoning.score_semantics import validate_no_incompatible_score_combination
from backend.app.safety.screener import SafetyScreener
from ml.evaluation.v5_0_e.exposure_auditor import build_dataset_exposure_register
from ml.evaluation.v5_0_e.historical_release_verifier import verify_all_frozen_layers
from ml.evaluation.v5_0_e.statistical_evaluators import _wilson_ci


def test_historical_release_and_all_frozen_artifacts_integrity():
    res = verify_all_frozen_layers()
    assert res["historical_v2_to_v4_1"]["v4_1_conversation_manifest"] == "31/31"
    assert res["historical_v2_to_v4_1"]["all_verified"] is True
    assert res["all_frozen_ok"] is True


def test_dataset_exposure_classification_honesty():
    rows = build_dataset_exposure_register()
    by_key = {(r["dataset_id"], r["current_split"]): r for r in rows}
    assert by_key[("ddxplus", "locked_test_historically_exposed")]["fresh_independent_eligible"] is False
    assert by_key[("ddxplus", "validate")]["fresh_independent_eligible"] is False
    assert by_key[("nhamcs", "validation")]["fresh_independent_eligible"] is False
    assert by_key[("human_review_queue_v4_0_b", "PENDING_HUMAN_REVIEW")]["fresh_independent_eligible"] is False
    assert by_key[("mz10_heldout_test_quarantine", "QUARANTINE")]["fresh_independent_eligible"] is False
    assert by_key[("scin", "evaluation")]["fresh_independent_eligible"] is True


def test_wilson_ci_contains_point_estimates_and_evaluated_metrics():
    lo, hi = _wilson_ci(85, 100)
    assert lo <= 0.85 <= hi
    bq_p = ROOT / "artifacts" / "evaluation_v5_0_e" / "results" / "bayesian_and_questioning.json"
    if bq_p.is_file():
        bq = json.loads(bq_p.read_text(encoding="utf-8"))
        vfi = bq["validate_full_info"]
        assert vfi["top1_ci95"][0] <= vfi["top1"] <= vfi["top1_ci95"][1]


def test_evidence_projection_blocks_ambiguous_partial_and_non_patient():
    pl = {
        "observed_answers": {
            "E_91": {"presence_status": "PRESENT", "value": None},
            "E_53": {"presence_status": "PRESENT", "value": None},  # AMBIGUOUS
            "E_7": {"presence_status": "PRESENT", "value": None},   # PARTIAL_MAPPING
            "E_201": {"presence_status": "PRESENT", "value": None, "experiencer": "FAMILY"},
        },
        "pending_proposals": [{"proposal_id": "p1", "evidence_id": "E_66", "proposed_assertion": "PRESENT", "status": "AWAITING_CONFIRMATION"}],
        "proposal_audit_log": [],
        "license_profile": "research_only",
    }
    led = build_ledger_from_session_payload("v5e_proj", pl, revision=1, include_pending=True)
    conf = ledger_confirmed_only(led)
    assert len(conf) == 4
    pr_assoc = project_ledger_for_engine(led, "association_research_only_cohort_4", target_license="research_only")
    assert pr_assoc["coverage"].ambiguous_observation_count >= 1
    assert pr_assoc["coverage"].partial_mapping_count >= 1
    elig = {r.target_feature for r in pr_assoc["records"] if r.eligible}
    assert len(elig) == 1  # Only E_91 fever eligible!


def test_score_isolation_and_capability_registry():
    caps = discover_engine_capabilities()
    assert len(caps) == 14
    assert caps["ddxplus_bayesian_eig_v3"].activation_status == "LEGACY_DEFAULT_ACTIVE"
    with pytest.raises(ValueError, match="SCORE_SEMANTICS_VIOLATION"):
        validate_no_incompatible_score_combination([ScoreType.CONDITIONAL_PHENOTYPE_FREQUENCY, ScoreType.CLOSED_SET_MODEL_PROBABILITY])


def test_safety_regression_mandatory_rules():
    sc = SafetyScreener(initialized=True)
    assert sc.screen(["I have crushing chest pain and shortness of breath"], {}).escalation_required is True
    assert sc.screen(["Sudden paralysis and slurred speech"], {}).escalation_required is True
    assert sc.screen(["No crushing chest pain, mild cough only"], {}).escalation_required is False
