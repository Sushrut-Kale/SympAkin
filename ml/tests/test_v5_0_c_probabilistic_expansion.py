"""Comprehensive Automated Verification Suite for SYMPAKIN V5.0-C (Section 53)."""

from __future__ import annotations

import json
import socket
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.probabilistic_expansion.bayesian_model import SparseBernoulliNB, stable_log_posterior
from ml.probabilistic_expansion.categorical_model import MixedParentGatedDDXPlusNB
from ml.probabilistic_expansion.configuration import load_v5_0_c_config, sha256_file
from ml.probabilistic_expansion.ddxplus_evidence_bridge import build_ddxplus_evidence_crosswalk
from ml.probabilistic_expansion.disease_identity_bridge import reconcile_49_ddxplus_diseases
from ml.probabilistic_expansion.inference_engine import ProbabilisticResearchEngine
from ml.probabilistic_expansion.missingness_model import filter_and_partition_evidence
from ml.probabilistic_expansion.prior_estimator import estimate_source_class_priors
from ml.probabilistic_expansion.schemas import PriorSemanticsType
from ml.probabilistic_expansion.split_guard import (
    assert_no_forbidden_features,
    deterministic_patient_group_split,
    verify_group_split_zero_overlap,
)


def test_ddxplus_223_evidence_bridge_and_categorical_preservation():
    cfg = load_v5_0_c_config()
    cw = build_ddxplus_evidence_crosswalk(cfg)
    assert cw["total_definitions"] == 223
    df = cw["crosswalk_df"]
    assert df["ddxplus_evidence_id"].nunique() == 223
    assert df["original_source_key"].nunique() == 223
    # Verify composite pain items preserve categorical/multiselect values cleanly without flattening into 1 symptom
    e55 = df[df["ddxplus_evidence_id"] == "E_55"].iloc[0]
    assert e55["bridge_classification"] == "VERIFIED_COMPOSITE"
    assert len(e55["possible_values"]) > 100
    assert cw["total_value_tokens"] >= 700


def test_disease_identity_sarcoidosis_and_statistical_eligibility():
    cfg = load_v5_0_c_config()
    dis = reconcile_49_ddxplus_diseases(cfg)
    assert dis["total_v3_classes"] == 49
    assert dis["frozen_v3_classes_preserved"] is True
    sarc = dis["crosswalk_df"][dis["crosswalk_df"]["v3_disease_id"] == "MONDO:0008399"].iloc[0]
    assert sarc["v5_0_a_canonical_id"] == "CANDIS_a5a6aaa1fa839e"
    assert sarc["corrected_canonical_id"] == "CANDIS_6449c372dfbf5d"


def test_split_isolation_forbidden_features_and_missingness():
    pids = ["p1", "p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10"]
    sp = deterministic_patient_group_split(pids)
    assert sp[0] == sp[1]  # same patient_id stays in same split!
    audit = verify_group_split_zero_overlap(pids, sp)
    assert audit["cross_split_patient_overlap"] == 0

    with pytest.raises(ValueError, match="LEAKAGE_VIOLATION"):
        assert_no_forbidden_features(["rfv::100", "triage_label", "age_bin_0"])

    # Six-state evidence partition & confirmation-first check
    part = filter_and_partition_evidence([
        {"evidence_id": "E_91", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"},
        {"evidence_id": "E_201", "evidence_state": "UNKNOWN", "confirmation_status": "CONFIRMED"},
        {"evidence_id": "E_66", "evidence_state": "PRESENT", "confirmation_status": "UNCONFIRMED"},
    ])
    assert len(part["present"]) == 1
    assert len(part["uncertain_or_unknown"]) == 1
    assert len(part["rejected_unconfirmed"]) == 1


def test_bayesian_normalization_unasked_zero_delta_and_prior_restriction():
    from scipy import sparse
    X = sparse.csr_matrix([[1, 0, 1], [1, 1, 0], [0, 1, 1], [0, 0, 1]], dtype=np.float32)
    y = np.array([0, 0, 1, 1], dtype=np.int32)
    nb = SparseBernoulliNB.fit(X, y, ["C0", "C1"], ["f0", "f1", "f2"], prior_semantics=PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY)
    lp_a = nb.predict_log_scores_observed([0], [])
    lp_b = nb.predict_log_scores_observed([0], [1])
    assert not np.allclose(lp_a, lp_b)  # Explicit ABSENT alters score
    p = stable_log_posterior(lp_a)
    assert abs(float(np.sum(p)) - 1.0) < 1e-7

    with pytest.raises(ValueError, match="Positive-only"):
        estimate_source_class_priors(y, 2, prior_semantics=PriorSemanticsType.CASE_SERIES_ASCERTAINMENT_NOT_PRIOR)


def test_serialization_license_confirmation_frozen_v3_and_offline():
    cfg = load_v5_0_c_config()
    art = Path(cfg["artifacts_dir"])
    # Preserve V3.1 checksum untouched
    v3_man = json.loads((Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3/model_manifest.json")).read_text(encoding="utf-8"))
    assert sha256_file(Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3") / v3_man["artifact_file"]) == v3_man["artifact_checksum"]

    # Tamper detection on MixedParentGatedDDXPlusNB
    if (art / "models" / "ddxplus_mixed_parent_nb_v5c_weights.npz").is_file():
        import shutil
        tmp = Path(tempfile.mkdtemp(prefix="v5c_test_"))
        shutil.copy2(art / "models" / "ddxplus_mixed_parent_nb_v5c_weights.npz", tmp / "ddxplus_mixed_parent_nb_v5c_weights.npz")
        shutil.copy2(art / "models" / "ddxplus_mixed_parent_nb_v5c_meta.json", tmp / "ddxplus_mixed_parent_nb_v5c_meta.json")
        m = json.loads((tmp / "ddxplus_mixed_parent_nb_v5c_meta.json").read_text(encoding="utf-8"))
        m["weights_sha256"] = "deadbeef" * 8
        (tmp / "ddxplus_mixed_parent_nb_v5c_meta.json").write_text(json.dumps(m), encoding="utf-8")
        with pytest.raises(ValueError, match="Tampered"):
            MixedParentGatedDDXPlusNB.load(tmp, "ddxplus_mixed_parent_nb_v5c")

    # End-to-end offline inference, license quarantine & positive-only guard
    if (art / "registry" / "PROBABILISTIC_MODEL_REGISTRY.json").is_file():
        orig = socket.socket.connect
        def _block(self, addr):
            host = addr[0] if isinstance(addr, tuple) and addr else str(addr)
            if host not in ("127.0.0.1", "::1", "localhost"):
                raise OSError("Blocked")
            return orig(self, addr)
        socket.socket.connect = _block
        try:
            eng = ProbabilisticResearchEngine("ddxplus_mixed_parent_nb_v5c", cfg=cfg)
            assert eng.registry["v5_0_c_models_activated_in_sessions"] is False
            resp = eng.predict([
                {"evidence_id": "E_91", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": "unrestricted"},
                {"evidence_id": "E_201", "evidence_state": "UNKNOWN", "confirmation_status": "CONFIRMED", "license_profile": "unrestricted"},
                {"evidence_id": "E_66", "evidence_state": "PRESENT", "confirmation_status": "UNCONFIRMED", "license_profile": "unrestricted"},
            ])
            assert resp.observed_present_count == 1
            assert resp.rejected_unconfirmed_count == 1
            assert resp.activation_status == "RESEARCH_ONLY_DEVELOPMENT_NOT_ACTIVATED"

            with pytest.raises(PermissionError):
                eng.predict([{"evidence_id": "E_91", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": "unverified_quarantine"}])

            eng_pp = ProbabilisticResearchEngine("phenopacket_conditional_phenotype_v5c", cfg=cfg)
            with pytest.raises(ValueError, match="BLOCKED"):
                eng_pp.predict([{"evidence_id": "HP:0001263", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"}])
        finally:
            socket.socket.connect = orig
