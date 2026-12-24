"""Phase 13 Unit, Property-Based, Leakage, and Model Registry Validation Tests."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

from backend.app.inference.math_engine import (
    apply_temperature_scaling_log_probs,
    binary_evidence_log_likelihood,
    categorical_evidence_log_likelihood,
    expected_information_gain_binary_batch,
    expected_information_gain_multivalue,
    log_sum_exp,
    normalize_log_posterior,
    shannon_entropy_bits,
)
from backend.app.questioning.eig_policy import (
    evaluate_stopping_criteria,
    filter_eligible_evidences,
    select_next_question_eig,
)
from ml.model_registry.registry import ModelCompatibilityError, load_verified_bayesian_artifact
from ml.preprocessing.leakage_prevention import (
    LeakageViolationError,
    LockedSplitGuard,
    PatientSimulatorView,
    assert_no_target_columns,
)


def test_math_reference_log_sum_exp_and_normalization() -> None:
    target = np.array([0.2, 0.3, 0.5], dtype=np.float64)
    extreme_log = np.log(target) - 1000.0
    probs = normalize_log_posterior(extreme_log)
    assert np.allclose(probs, target, atol=1e-12)
    assert abs(float(np.sum(probs)) - 1.0) < 1e-12

    with pytest.raises(ValueError):
        log_sum_exp(np.array([-np.inf, -np.inf]))
    with pytest.raises(ValueError):
        log_sum_exp(np.array([np.nan, 0.0]))


def test_math_reference_shannon_entropy_and_eig() -> None:
    assert abs(shannon_entropy_bits(np.array([0.25, 0.25, 0.25, 0.25])) - 2.0) < 1e-12
    assert abs(shannon_entropy_bits(np.array([1.0, 0.0, 0.0])) - 0.0) < 1e-12
    assert abs(shannon_entropy_bits(np.array([0.5, 0.5])) - 1.0) < 1e-12

    # Analytic EIG check: Q0 perfectly separates d0 (p=1) vs d1 (p=0) -> EIG = 1.0 bit; Q1 uninformative (0.5 vs 0.5) -> EIG = 0.0
    post = np.array([0.5, 0.5])
    p_yes = np.array([[1.0 - 1e-12, 1e-12], [0.5, 0.5]])
    eigs = expected_information_gain_binary_batch(post, p_yes)
    assert eigs[0] > 0.999
    assert eigs[1] < 1e-9

    # Multivalue EIG check (3 classes, 3 mutually exclusive signatures)
    eig_mv = expected_information_gain_multivalue(
        np.array([1 / 3, 1 / 3, 1 / 3]),
        [np.array([1.0, 1e-12, 1e-12]), np.array([1e-12, 1.0, 1e-12]), np.array([1e-12, 1e-12, 1.0])],
    )
    assert eig_mv > 1.58


def test_six_value_presence_semantics_never_conflate_unknown_with_absent() -> None:
    p = np.array([0.8, 0.2], dtype=np.float64)
    dl_pres = binary_evidence_log_likelihood(p, "PRESENT")
    dl_abs = binary_evidence_log_likelihood(p, "ABSENT")
    assert dl_pres[0] > dl_pres[1]
    assert dl_abs[1] > dl_abs[0]

    for non_neg in ("UNKNOWN", "NOT_ASKED", "NOT_APPLICABLE", "UNCERTAIN"):
        dl = binary_evidence_log_likelihood(p, non_neg)
        assert np.all(dl == 0.0), f"{non_neg} must yield exact 0.0 delta, never ABSENT"

    assert np.all(categorical_evidence_log_likelihood(p, "UNKNOWN") == 0.0)


def test_property_invariants_200_random_trials() -> None:
    rng = np.random.default_rng(12345)
    for _ in range(200):
        k = int(rng.integers(2, 50))
        m = int(rng.integers(1, 30))
        raw_lp = rng.uniform(-500.0, 10.0, size=k)
        p = normalize_log_posterior(raw_lp)
        assert np.all(np.isfinite(p))
        assert np.all(p >= 0.0)
        assert abs(float(np.sum(p)) - 1.0) < 1e-9

        h = shannon_entropy_bits(p)
        assert -1e-12 <= h <= np.log2(k) + 1e-9

        p_yes = rng.uniform(0.0, 1.0, size=(m, k))
        eigs = expected_information_gain_binary_batch(p, p_yes)
        assert np.all(eigs >= 0.0)
        assert np.all(eigs <= h + 1e-9)

        # Temperature monotonicity: higher T increases or preserves entropy
        p_cool = apply_temperature_scaling_log_probs(raw_lp, 0.5)
        p_warm = apply_temperature_scaling_log_probs(raw_lp, 3.0)
        assert shannon_entropy_bits(p_warm) >= shannon_entropy_bits(p_cool) - 1e-9


def test_leakage_guards_and_simulator_isolation() -> None:
    guard = LockedSplitGuard(allow_locked_test=False)
    with pytest.raises(LeakageViolationError):
        guard.assert_split_allowed("test", "evaluate")
    with pytest.raises(LeakageViolationError):
        guard.assert_split_allowed("validate", "train")
    with pytest.raises(LeakageViolationError):
        assert_no_target_columns(["age", "sex", "diagnosis_id"])

    sim = PatientSimulatorView(
        patient_id="P_TEST_1",
        age=35.0,
        sex="M",
        initial_evidence="E_91",
        hidden_evidences={"E_91": True, "E_201": True, "E_53": False},
        hidden_diagnosis="ICD10CM:J069",
    )
    st = sim.initial_disclosed_state()
    assert "E_201" not in st.observed_answers
    assert "E_53" not in st.observed_answers
    assert sim.answer_question("E_201") is True
    assert sim.answer_question("E_999", default_binary=False) is False


def test_question_eligibility_stopping_and_abstention() -> None:
    ev_meta = {
        "E_1": {"question_en": "Are you pregnant?", "data_type": "B"},
        "E_2": {"question_en": "Do you have fever?", "data_type": "B"},
        "E_3": {"question_en": "Do you have cough?", "data_type": "B"},
    }
    elig = filter_eligible_evidences(["E_1", "E_2", "E_3"], ev_meta, {"E_2": True}, age=30.0, sex="M")
    assert "E_1" not in elig  # pregnant skipped for biological male
    assert "E_2" not in elig  # already asked
    assert elig == ["E_3"]

    dec_abstain = evaluate_stopping_criteria(np.array([0.2, 0.2, 0.2, 0.2, 0.2]), 20, 20, 0.01)
    assert dec_abstain.should_stop and dec_abstain.abstain

    dec_esc = evaluate_stopping_criteria(np.array([0.5, 0.5]), 0, 20, 0.5, safety_escalation_triggered=True)
    assert dec_esc.should_stop and dec_esc.reason == "EMERGENCY_ESCALATION_TRIGGERED"


def test_model_registry_checksum_and_tamper_detection(tmp_path: Path) -> None:
    model_dir = Path(r"S:\SympAkin\artifacts\models\ddxplus_bayesian_eig_v3")
    if not model_dir.exists():
        pytest.skip("Model artifact not yet generated")
    arrays, manifest = load_verified_bayesian_artifact(model_dir, expected_dataset_version="V2_FROZEN_2026_12_24")
    assert "prior_probs" in arrays

    # Wrong schema/dataset version blocked
    with pytest.raises(ModelCompatibilityError):
        load_verified_bayesian_artifact(model_dir, expected_dataset_version="WRONG_VERSION")

    # Corrupted weight bytes blocked by SHA256 verification
    tampered = tmp_path / "tampered_model"
    shutil.copytree(model_dir, tampered)
    wp = tampered / "model_weights.npz"
    wp.write_bytes(wp.read_bytes()[:-10] + b"CORRUPTED!")
    with pytest.raises(ModelCompatibilityError):
        load_verified_bayesian_artifact(tampered)
