"""Stages 12-16 Runner: Train & Calibrate Source-Specific Probabilistic Research Models (Memory-Bounded CPU)."""

from __future__ import annotations

import gc
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import psutil
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.preprocessing.ddxplus_builder import build_split_arrays
from ml.preprocessing.leakage_prevention import LockedSplitGuard
from ml.probabilistic_expansion.bayesian_model import SparseBernoulliNB, stable_log_posterior
from ml.probabilistic_expansion.calibration import compare_calibration_methods
from ml.probabilistic_expansion.categorical_model import (
    MixedParentGatedDDXPlusNB,
    fit_phenopacket_conditional_phenotype_model,
)
from ml.probabilistic_expansion.configuration import ensure_v5_0_c_dirs, load_v5_0_c_config, sha256_file, write_clean_json
from ml.probabilistic_expansion.discriminative_model import NativeLightGBMModel, SparseLinearLogitModel
from ml.probabilistic_expansion.evaluation import evaluate_full_metrics
from ml.probabilistic_expansion.feature_harmonizer import build_cdc_encounter_dataset
from ml.probabilistic_expansion.hierarchical_model import HierarchicalShrunkNB
from ml.probabilistic_expansion.model_registry import build_probabilistic_model_registry
from ml.probabilistic_expansion.prior_estimator import estimate_source_class_priors
from ml.probabilistic_expansion.schemas import PriorSemanticsType


def _stratified_subsample(y: np.ndarray, max_n: int, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = len(y)
    if n <= max_n:
        return np.arange(n)
    frac = max_n / float(n)
    keep = []
    for c in np.unique(y):
        c_idx = np.where(y == c)[0]
        m = max(1, int(round(len(c_idx) * frac)))
        keep.append(rng.choice(c_idx, size=min(len(c_idx), m), replace=False))
    return np.sort(np.concatenate(keep))


def main() -> None:
    cfg = load_v5_0_c_config()
    dirs = ensure_v5_0_c_dirs(cfg)
    art, docs = dirs["artifacts"], dirs["docs"]
    models_dir = art / "models"
    proc = psutil.Process()
    t_start = time.perf_counter()

    # =========================================================================
    # 1. DDXPLUS CLOSED-SET MODELS (train_fit -> calibration -> validate ONLY!)
    # =========================================================================
    guard = LockedSplitGuard(allow_locked_test=False)
    meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    cw_df = pd.read_parquet(art / "bridges" / "ddxplus_223_evidence_crosswalk.parquet")
    dis_rec = pd.read_parquet(art / "bridges" / "ddxplus_49_disease_identity_bridge.parquet")
    k_ddx = len(meta["diseases"])
    ddx_classes = [d["disease_id"] for d in meta["diseases"]]

    tr = build_split_arrays("train_fit", guard, "train", meta=meta)
    ca = build_split_arrays("calibration", guard, "calibrate", meta=meta)
    va = build_split_arrays("validate", guard, "validate", meta=meta)
    X_tr, y_tr = tr["X"], tr["y"]
    X_ca, y_ca = ca["X"], ca["y"]
    X_va, y_va = va["X"], va["y"]

    ddx_baselines: dict[str, Any] = {}

    # Baseline A: Dataset-prior only
    pri_ddx = estimate_source_class_priors(y_tr, k_ddx, prior_semantics=PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR)
    p_prior_va = np.broadcast_to(pri_ddx["empirical_probs"][None, :], (len(y_va), k_ddx)).copy()
    ddx_baselines["dataset_prior_only"] = evaluate_full_metrics("dataset_prior_only", p_prior_va, y_va, k_ddx)

    # Model B: Sparse Bernoulli NB on raw 363 tokens (alpha sweep [0.5, 1.0, 2.0])
    t1 = time.perf_counter()
    bnb_hp_trials = []
    best_bnb, best_bnb_nll, best_alpha = None, 999.0, 1.0
    for alpha in (0.5, 1.0, 2.0):
        m_bnb = SparseBernoulliNB.fit(X_tr, y_tr, ddx_classes, meta["vocab_tokens"], alpha=alpha, prior_semantics=PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR)
        p_ca = m_bnb.predict_proba(X_ca)
        nll_c = -float(np.mean(np.log(np.clip(p_ca[np.arange(len(y_ca)), y_ca], 1e-12, 1.0))))
        bnb_hp_trials.append({"alpha": alpha, "cal_nll": round(nll_c, 5)})
        if nll_c < best_bnb_nll:
            best_bnb_nll, best_bnb, best_alpha = nll_c, m_bnb, alpha
    t_bnb = time.perf_counter() - t1
    cal_bnb = compare_calibration_methods(best_bnb.predict_log_scores_matrix(X_ca), y_ca, best_bnb.predict_log_scores_matrix(X_va), y_va)
    p_va_bnb = best_bnb.predict_proba(X_va, temperature=cal_bnb["optimal_temperature"])
    ddx_baselines["sparse_bernoulli_nb"] = {**evaluate_full_metrics("sparse_bernoulli_nb", p_va_bnb, y_va, k_ddx), "train_s": round(t_bnb, 2), "best_alpha": best_alpha}

    # Model C/D: Mixed Parent-Gated Categorical+Bernoulli NB (+ Demographics)
    t1 = time.perf_counter()
    mixed_nb = MixedParentGatedDDXPlusNB.fit_from_ddxplus_split(X_tr, y_tr, tr["age"], tr["sex_m"], meta, cw_df, alpha=1.0, dirichlet_alpha=0.5)
    t_mnb = time.perf_counter() - t1
    cal_mnb_logits = mixed_nb.predict_log_scores_matrix(X_ca, age=ca["age"], sex_m=ca["sex_m"])
    val_mnb_logits = mixed_nb.predict_log_scores_matrix(X_va, age=va["age"], sex_m=va["sex_m"])
    cal_mnb = compare_calibration_methods(cal_mnb_logits, y_ca, val_mnb_logits, y_va)
    T_mnb = cal_mnb["optimal_temperature"]
    p_va_mnb = stable_log_posterior(val_mnb_logits, temperature=T_mnb)
    mnb_art = mixed_nb.save(models_dir, "ddxplus_mixed_parent_nb_v5c")
    ddx_baselines["mixed_parent_gated_nb"] = {**evaluate_full_metrics("mixed_parent_gated_nb", p_va_mnb, y_va, k_ddx), "train_s": round(t_mnb, 2), "T": T_mnb}

    # Model I: Hierarchical Body-System/Category Shrunk NB
    t1 = time.perf_counter()
    # Map clinical categories via dis_rec if available
    v5a_elig = pd.read_parquet(Path(cfg["v5_0_a_dir"]) / "eligibility" / "disease_statistical_eligibility.parquet", columns=["canonical_disease_id", "clinical_category"])
    cat_lu = dict(zip(v5a_elig["canonical_disease_id"], v5a_elig["clinical_category"]))
    ddx_groups = [str(cat_lu.get(cd, "OTHER")) for cd in dis_rec.sort_values("v3_class_index")["corrected_canonical_id"]]
    hnb = HierarchicalShrunkNB.fit(X_tr, y_tr, ddx_classes, group_ids=ddx_groups, shrinkage_lambda=10.0, prior_semantics=PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR)
    t_hnb = time.perf_counter() - t1
    cal_hnb = compare_calibration_methods(hnb.predict_log_scores_matrix(X_ca), y_ca, hnb.predict_log_scores_matrix(X_va), y_va)
    p_va_hnb = hnb.predict_proba(X_va, temperature=cal_hnb["optimal_temperature"])
    ddx_baselines["hierarchical_shrunk_nb"] = {**evaluate_full_metrics("hierarchical_shrunk_nb", p_va_hnb, y_va, k_ddx), "train_s": round(t_hnb, 2), "T": cal_hnb["optimal_temperature"]}

    # Model E & F: Bounded stratified train_fit subset (120,000 rows) for Logistic Regression & LightGBM CPU memory safety
    sub_idx = _stratified_subsample(y_tr, max_n=120_000, seed=42)
    X_sub, y_sub = X_tr[sub_idx], y_tr[sub_idx]

    t1 = time.perf_counter()
    ddx_lr = SparseLinearLogitModel.fit(X_sub, y_sub, ddx_classes, meta["vocab_tokens"], C=2.0, max_iter=150)
    t_dlr = time.perf_counter() - t1
    cal_dlr = compare_calibration_methods(ddx_lr.predict_logits(X_ca), y_ca, ddx_lr.predict_logits(X_va), y_va)
    p_va_dlr = ddx_lr.predict_proba(X_va, temperature=cal_dlr["optimal_temperature"])
    ddx_lr_art = ddx_lr.save(models_dir, "ddxplus_logreg_v5c")
    ddx_baselines["logistic_regression_120k"] = {**evaluate_full_metrics("logistic_regression_120k", p_va_dlr, y_va, k_ddx), "train_s": round(t_dlr, 2), "T": cal_dlr["optimal_temperature"], "train_rows": int(len(sub_idx))}

    t1 = time.perf_counter()
    ddx_lgb = NativeLightGBMModel.fit(X_sub, y_sub, ddx_classes, meta["vocab_tokens"], cfg=cfg, n_estimators=40)
    t_dlgb = time.perf_counter() - t1
    cal_dlgb = compare_calibration_methods(ddx_lgb.predict_logits(X_ca), y_ca, ddx_lgb.predict_logits(X_va), y_va)
    p_va_dlgb = ddx_lgb.predict_proba(X_va, temperature=cal_dlgb["optimal_temperature"])
    ddx_lgb_art = ddx_lgb.save(models_dir, "ddxplus_lightgbm_v5c")
    ddx_baselines["lightgbm_40trees_120k"] = {**evaluate_full_metrics("lightgbm_40trees_120k", p_va_dlgb, y_va, k_ddx), "train_s": round(t_dlgb, 2), "T": cal_dlgb["optimal_temperature"], "train_rows": int(len(sub_idx))}

    # Free large DDXPlus training matrices immediately
    del tr, ca, va, X_tr, X_ca, X_va, X_sub, y_sub, p_va_bnb, p_va_mnb, p_va_hnb, p_va_dlr, p_va_dlgb, cal_mnb_logits, val_mnb_logits
    gc.collect()

    # =========================================================================
    # 2. NHAMCS SOURCE-SPECIFIC REAL CLINICAL ED FREQUENT CONDITIONS (14-CLASS)
    # =========================================================================
    nh = build_cdc_encounter_dataset("nhamcs", cfg=cfg, min_rfv_train_df=10)
    sp_n = nh["splits"]
    m_tr, m_ca, m_va = sp_n == "train", sp_n == "calibration", sp_n == "validation"
    X_nh_tr, y_nh_tr = nh["X"][m_tr], nh["y"][m_tr]
    X_nh_ca, y_nh_ca = nh["X"][m_ca], nh["y"][m_ca]
    X_nh_va, y_nh_va = nh["X"][m_va], nh["y"][m_va]
    pids_nh_va = nh["patient_ids"][m_va]
    k_nh = len(nh["classes"])

    nh_baselines: dict[str, Any] = {}
    pri_nh = estimate_source_class_priors(y_nh_tr, k_nh, prior_semantics=PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY)
    nh_baselines["dataset_prior_only"] = evaluate_full_metrics("nh_dataset_prior_only", np.broadcast_to(pri_nh["empirical_probs"][None, :], (len(y_nh_va), k_nh)).copy(), y_nh_va, k_nh, patient_ids=pids_nh_va)

    t1 = time.perf_counter()
    nh_nb = SparseBernoulliNB.fit(X_nh_tr, y_nh_tr, nh["classes"], nh["feature_names"], alpha=1.0, prior_semantics=PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY)
    t_nhnb = time.perf_counter() - t1
    cal_nh_nb = compare_calibration_methods(nh_nb.predict_log_scores_matrix(X_nh_ca), y_nh_ca, nh_nb.predict_log_scores_matrix(X_nh_va), y_nh_va)
    nh_nb_art = nh_nb.save(models_dir, "nhamcs_ed_nb_v5c")
    nh_baselines["nhamcs_bernoulli_nb"] = {**evaluate_full_metrics("nhamcs_bernoulli_nb", nh_nb.predict_proba(X_nh_va, temperature=cal_nh_nb["optimal_temperature"]), y_nh_va, k_nh, patient_ids=pids_nh_va), "train_s": round(t_nhnb, 3), "T": cal_nh_nb["optimal_temperature"]}

    # Imbalance-balanced Logistic Regression vs standard LR
    nh_hp_trials = []
    best_nh_lr, best_nh_f1, best_nh_cw = None, -1.0, None
    for cw_opt in (None, "balanced"):
        for c_reg in (0.5, 1.0):
            clf = SparseLinearLogitModel.fit(X_nh_tr, y_nh_tr, nh["classes"], nh["feature_names"], C=c_reg, class_weight=cw_opt, max_iter=300)
            p_ca = clf.predict_proba(X_nh_ca)
            ev_c = evaluate_full_metrics(f"lr_{cw_opt}_{c_reg}", p_ca, y_nh_ca, k_nh)
            nh_hp_trials.append({"class_weight": str(cw_opt), "C": c_reg, "cal_macro_f1": ev_c["macro_f1"], "cal_nll": ev_c["nll"]})
            if ev_c["macro_f1"] > best_nh_f1:
                best_nh_f1, best_nh_lr, best_nh_cw = ev_c["macro_f1"], clf, f"{cw_opt}_C{c_reg}"

    t1 = time.perf_counter()
    nh_lr = SparseLinearLogitModel.fit(X_nh_tr, y_nh_tr, nh["classes"], nh["feature_names"], C=1.0, class_weight=None, max_iter=300)
    t_nhlr = time.perf_counter() - t1
    cal_nh_lr = compare_calibration_methods(nh_lr.predict_logits(X_nh_ca), y_nh_ca, nh_lr.predict_logits(X_nh_va), y_nh_va)
    nh_lr_art = nh_lr.save(models_dir, "nhamcs_ed_logreg_v5c")
    nh_baselines["nhamcs_logreg_unweighted"] = {**evaluate_full_metrics("nhamcs_logreg_unweighted", nh_lr.predict_proba(X_nh_va, temperature=cal_nh_lr["optimal_temperature"]), y_nh_va, k_nh, patient_ids=pids_nh_va), "train_s": round(t_nhlr, 3), "T": cal_nh_lr["optimal_temperature"]}

    nh_lr_bal = SparseLinearLogitModel.fit(X_nh_tr, y_nh_tr, nh["classes"], nh["feature_names"], C=0.5, class_weight="balanced", max_iter=300)
    cal_nh_lrb = compare_calibration_methods(nh_lr_bal.predict_logits(X_nh_ca), y_nh_ca, nh_lr_bal.predict_logits(X_nh_va), y_nh_va)
    nh_baselines["nhamcs_logreg_balanced"] = {**evaluate_full_metrics("nhamcs_logreg_balanced", nh_lr_bal.predict_proba(X_nh_va, temperature=cal_nh_lrb["optimal_temperature"]), y_nh_va, k_nh, patient_ids=pids_nh_va), "T": cal_nh_lrb["optimal_temperature"]}

    t1 = time.perf_counter()
    nh_lgb = NativeLightGBMModel.fit(X_nh_tr, y_nh_tr, nh["classes"], nh["feature_names"], cfg=cfg, n_estimators=60)
    t_nhlgb = time.perf_counter() - t1
    cal_nh_lgb = compare_calibration_methods(nh_lgb.predict_logits(X_nh_ca), y_nh_ca, nh_lgb.predict_logits(X_nh_va), y_nh_va)
    nh_lgb_art = nh_lgb.save(models_dir, "nhamcs_ed_lightgbm_v5c")
    nh_baselines["nhamcs_lightgbm"] = {**evaluate_full_metrics("nhamcs_lightgbm", nh_lgb.predict_proba(X_nh_va, temperature=cal_nh_lgb["optimal_temperature"]), y_nh_va, k_nh, patient_ids=pids_nh_va), "train_s": round(t_nhlgb, 3), "T": cal_nh_lgb["optimal_temperature"]}

    # Binary target metrics for COVID-19 (idx 0: U071) & Alcohol abuse (idx 7: F101)
    p_nh_va = nh_lr.predict_proba(X_nh_va, temperature=cal_nh_lr["optimal_temperature"])
    binary_targets = {}
    for cls_code in ("ICD10CM:U071", "ICD10:F101"):
        ci = nh["classes"].index(cls_code)
        yb = (y_nh_va == ci).astype(np.int32)
        pb = p_nh_va[:, ci]
        binary_targets[cls_code] = {
            "val_positives": int(np.sum(yb)),
            "val_total": int(len(yb)),
            "auroc": round(float(roc_auc_score(yb, pb)), 4),
            "pr_auc": round(float(average_precision_score(yb, pb)), 4),
        }

    # =========================================================================
    # 3. NAMCS SOURCE-SPECIFIC AMBULATORY FREQUENT CONDITIONS (4-CLASS)
    # =========================================================================
    na = build_cdc_encounter_dataset("namcs", cfg=cfg, min_rfv_train_df=10, shared_rfv_vocab=nh["rfv_vocab"])
    sp_a = na["splits"]
    ma_tr, ma_ca, ma_va = sp_a == "train", sp_a == "calibration", sp_a == "validation"
    X_na_tr, y_na_tr = na["X"][ma_tr], na["y"][ma_tr]
    X_na_ca, y_na_ca = na["X"][ma_ca], na["y"][ma_ca]
    X_na_va, y_na_va = na["X"][ma_va], na["y"][ma_va]
    k_na = len(na["classes"])

    na_nb = SparseBernoulliNB.fit(X_na_tr, y_na_tr, na["classes"], na["feature_names"], alpha=1.0, prior_semantics=PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY)
    cal_na_nb = compare_calibration_methods(na_nb.predict_log_scores_matrix(X_na_ca), y_na_ca, na_nb.predict_log_scores_matrix(X_na_va), y_na_va)
    na_nb_art = na_nb.save(models_dir, "namcs_ambulatory_nb_v5c")
    na_baselines = {
        "namcs_bernoulli_nb": evaluate_full_metrics("namcs_bernoulli_nb", na_nb.predict_proba(X_na_va, temperature=cal_na_nb["optimal_temperature"]), y_na_va, k_na, patient_ids=na["patient_ids"][ma_va]),
    }
    na_lr = SparseLinearLogitModel.fit(X_na_tr, y_na_tr, na["classes"], na["feature_names"], C=1.0, max_iter=250)
    cal_na_lr = compare_calibration_methods(na_lr.predict_logits(X_na_ca), y_na_ca, na_lr.predict_logits(X_na_va), y_na_va)
    na_baselines["namcs_logreg"] = evaluate_full_metrics("namcs_logreg", na_lr.predict_proba(X_na_va, temperature=cal_na_lr["optimal_temperature"]), y_na_va, k_na, patient_ids=na["patient_ids"][ma_va])

    # =========================================================================
    # 4. PHENOPACKET-STORE POSITIVE-ONLY CONDITIONAL PHENOTYPE ESTIMATOR
    # =========================================================================
    pp_model = fit_phenopacket_conditional_phenotype_model(cfg=cfg, min_cases=50)
    pp_path = models_dir / "phenopacket_conditional_phenotype_v5c.json"
    write_clean_json(pp_path, pp_model)
    pp_sha = sha256_file(pp_path)

    # =========================================================================
    # 5. REGISTER ALL MODELS WITH RESEARCH_ONLY_DEVELOPMENT_NOT_ACTIVATED
    # =========================================================================
    reg_entries = [
        {
            "model_id": "ddxplus_mixed_parent_nb_v5c",
            "model_version": "5.0.0-c",
            "model_family": "MixedParentGatedDDXPlusNB",
            "prediction_task": "TASK_DDXPLUS_49_CLOSED_SET",
            "source_population": "DDXPlus official train_fit (923,032) + calibration (102,570) -> validate (132,448)",
            "supported_classes_count": k_ddx,
            "supported_features_count": len(meta["vocab_tokens"]),
            "score_semantics": "CLOSED_SET_SYNTHETIC_PROBABILITY_NOT_CLINICAL_PREVALENCE",
            "prior_semantics": PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR.value,
            "license": "unrestricted",
            "calibrated_temperature": T_mnb,
            "calibration_results": cal_mnb,
            "development_metrics": ddx_baselines["mixed_parent_gated_nb"],
            "independent_evaluation_status": "HISTORICAL_V3_DDXPLUS_TEST_NOT_REOPENED_PENDING_V5_0_E",
            "clinical_validation_status": "UNVALIDATED_RESEARCH_PROTOTYPE",
            "artifact_checksums": mnb_art,
            "known_limitations": ["Trained on synthetic simulator data across 49 closed pathologies; not clinically validated."],
        },
        {
            "model_id": "ddxplus_logreg_v5c",
            "model_version": "5.0.0-c",
            "model_family": "SparseLinearLogitModel",
            "prediction_task": "TASK_DDXPLUS_49_CLOSED_SET",
            "source_population": "DDXPlus train_fit 120k stratified subset -> cal -> validate",
            "supported_classes_count": k_ddx,
            "supported_features_count": len(meta["vocab_tokens"]),
            "score_semantics": "CLOSED_SET_SYNTHETIC_PROBABILITY_NOT_CLINICAL_PREVALENCE",
            "prior_semantics": PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR.value,
            "license": "unrestricted",
            "calibrated_temperature": cal_dlr["optimal_temperature"],
            "calibration_results": cal_dlr,
            "development_metrics": ddx_baselines["logistic_regression_120k"],
            "independent_evaluation_status": "DEVELOPMENT_VALIDATED_ONLY",
            "clinical_validation_status": "UNVALIDATED_RESEARCH_PROTOTYPE",
            "artifact_checksums": ddx_lr_art,
            "known_limitations": ["Requires vectorized feature array at inference; research baseline."],
        },
        {
            "model_id": "ddxplus_lightgbm_v5c",
            "model_version": "5.0.0-c",
            "model_family": "NativeLightGBMModel",
            "prediction_task": "TASK_DDXPLUS_49_CLOSED_SET",
            "source_population": "DDXPlus train_fit 120k stratified subset -> cal -> validate",
            "supported_classes_count": k_ddx,
            "supported_features_count": len(meta["vocab_tokens"]),
            "score_semantics": "CLOSED_SET_SYNTHETIC_PROBABILITY_NOT_CLINICAL_PREVALENCE",
            "prior_semantics": PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR.value,
            "license": "unrestricted",
            "calibrated_temperature": cal_dlgb["optimal_temperature"],
            "calibration_results": cal_dlgb,
            "development_metrics": ddx_baselines["lightgbm_40trees_120k"],
            "independent_evaluation_status": "DEVELOPMENT_VALIDATED_ONLY",
            "clinical_validation_status": "UNVALIDATED_RESEARCH_PROTOTYPE",
            "artifact_checksums": ddx_lgb_art,
            "known_limitations": ["Tree-based interaction model on 120k subset; non-sequential closed-set benchmark."],
        },
        {
            "model_id": "nhamcs_ed_nb_v5c",
            "model_version": "5.0.0-c",
            "model_family": "SparseBernoulliNB",
            "prediction_task": "TASK_NHAMCS_ED_FREQUENT_14",
            "source_population": "CDC NHAMCS ED 2021 grouped patient split (train/cal/val)",
            "supported_classes_count": k_nh,
            "supported_features_count": len(nh["feature_names"]),
            "score_semantics": "ED_ENCOUNTER_CONDITIONAL_ICD_PROBABILITY_NOT_CLINICAL_TRUTH",
            "prior_semantics": PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY.value,
            "license": "unrestricted",
            "calibrated_temperature": cal_nh_nb["optimal_temperature"],
            "calibration_results": cal_nh_nb,
            "development_metrics": nh_baselines["nhamcs_bernoulli_nb"],
            "independent_evaluation_status": "BLOCKED_PENDING_CLINICAL_QUALIFICATION",
            "clinical_validation_status": "UNVALIDATED_BILLING_ICD_MODEL",
            "artifact_checksums": nh_nb_art,
            "known_limitations": ["Labels originate from unconfirmed ED billing/ICD10 encounter records; coarse NAMCS_RFV features yield modest discrimination."],
        },
        {
            "model_id": "nhamcs_ed_logreg_v5c",
            "model_version": "5.0.0-c",
            "model_family": "SparseLinearLogitModel",
            "prediction_task": "TASK_NHAMCS_ED_FREQUENT_14",
            "source_population": "CDC NHAMCS ED 2021 grouped patient split (train/cal/val)",
            "supported_classes_count": k_nh,
            "supported_features_count": len(nh["feature_names"]),
            "score_semantics": "ED_ENCOUNTER_CONDITIONAL_ICD_PROBABILITY_NOT_CLINICAL_TRUTH",
            "prior_semantics": PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY.value,
            "license": "unrestricted",
            "calibrated_temperature": cal_nh_lr["optimal_temperature"],
            "calibration_results": cal_nh_lr,
            "development_metrics": nh_baselines["nhamcs_logreg_unweighted"],
            "independent_evaluation_status": "BLOCKED_PENDING_CLINICAL_QUALIFICATION",
            "clinical_validation_status": "UNVALIDATED_BILLING_ICD_MODEL",
            "artifact_checksums": nh_lr_art,
            "known_limitations": ["Majority comparator OTHER_ED_DIAGNOSIS creates strong class imbalance; rare ED codes remain low recall."],
        },
        {
            "model_id": "nhamcs_ed_lightgbm_v5c",
            "model_version": "5.0.0-c",
            "model_family": "NativeLightGBMModel",
            "prediction_task": "TASK_NHAMCS_ED_FREQUENT_14",
            "source_population": "CDC NHAMCS ED 2021 grouped patient split (train/cal/val)",
            "supported_classes_count": k_nh,
            "supported_features_count": len(nh["feature_names"]),
            "score_semantics": "ED_ENCOUNTER_CONDITIONAL_ICD_PROBABILITY_NOT_CLINICAL_TRUTH",
            "prior_semantics": PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY.value,
            "license": "unrestricted",
            "calibrated_temperature": cal_nh_lgb["optimal_temperature"],
            "calibration_results": cal_nh_lgb,
            "development_metrics": nh_baselines["nhamcs_lightgbm"],
            "independent_evaluation_status": "BLOCKED_PENDING_CLINICAL_QUALIFICATION",
            "clinical_validation_status": "UNVALIDATED_BILLING_ICD_MODEL",
            "artifact_checksums": nh_lgb_art,
            "known_limitations": ["Trained strictly on pre-diagnosis RFV complaints, pain score, vitals, and demographics."],
        },
        {
            "model_id": "namcs_ambulatory_nb_v5c",
            "model_version": "5.0.0-c",
            "model_family": "SparseBernoulliNB",
            "prediction_task": "TASK_NAMCS_AMBULATORY_4",
            "source_population": "CDC NAMCS Ambulatory 2019 grouped patient split",
            "supported_classes_count": k_na,
            "supported_features_count": len(na["feature_names"]),
            "score_semantics": "AMBULATORY_ENCOUNTER_CONDITIONAL_ICD_FREQUENCY",
            "prior_semantics": PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY.value,
            "license": "unrestricted",
            "calibrated_temperature": cal_na_nb["optimal_temperature"],
            "calibration_results": cal_na_nb,
            "development_metrics": na_baselines["namcs_bernoulli_nb"],
            "independent_evaluation_status": "DOMAIN_COMPARATOR_ONLY",
            "clinical_validation_status": "UNVALIDATED_BILLING_ICD_MODEL",
            "artifact_checksums": na_nb_art,
            "known_limitations": ["Mostly chronic disease follow-up visits; incompatible with acute primary triage."],
        },
        {
            "model_id": "phenopacket_conditional_phenotype_v5c",
            "model_version": "5.0.0-c",
            "model_family": "PositiveOnlyConditionalPhenotypeEstimator",
            "prediction_task": "TASK_PHENOPACKET_CONDITIONAL_PHENOTYPE",
            "source_population": "Phenopacket Store curated genetic case reports (40 OMIM diseases >=50 cases)",
            "supported_classes_count": pp_model["supported_omim_count"],
            "supported_features_count": 0,
            "score_semantics": "CONDITIONAL_PHENOTYPE_FREQUENCY_NOT_DISEASE_PROBABILITY",
            "prior_semantics": PriorSemanticsType.CASE_SERIES_ASCERTAINMENT_NOT_PRIOR.value,
            "license": "unrestricted",
            "calibrated_temperature": 1.0,
            "calibration_results": {"note": "Not a disease classifier; emits conditional P(HP|OMIM,observed) with Wilson 95% CIs only."},
            "development_metrics": {"supported_omims": pp_model["supported_omim_count"], "total_cases": pp_model["total_case_count"]},
            "independent_evaluation_status": "CONDITIONAL_FEATURE_ESTIMATION_ONLY",
            "clinical_validation_status": "CASE_SERIES_ASCERTAINMENT_ONLY",
            "artifact_checksums": {"profile_json_sha256": pp_sha},
            "known_limitations": ["Positive-only rare genetic case reports without non-disease controls; P(d|x) strictly blocked."],
        },
    ]
    build_probabilistic_model_registry(
        reg_entries,
        [art / "registry" / "PROBABILISTIC_MODEL_REGISTRY.json", docs / "PROBABILISTIC_MODEL_REGISTRY.json"],
    )

    train_summary = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "ddxplus_baselines_on_validate": ddx_baselines,
        "ddxplus_calibration_comparison": {"sparse_bernoulli_nb": cal_bnb, "mixed_parent_gated_nb": cal_mnb, "hierarchical_shrunk_nb": cal_hnb, "logreg_120k": cal_dlr, "lightgbm_120k": cal_dlgb},
        "ddxplus_bnb_alpha_search": bnb_hp_trials,
        "nhamcs_counts": nh["split_audit"],
        "nhamcs_baselines_on_validate": nh_baselines,
        "nhamcs_calibration_comparison": {"nb": cal_nh_nb, "logreg": cal_nh_lr, "logreg_balanced": cal_nh_lrb, "lightgbm": cal_nh_lgb},
        "nhamcs_hp_search": nh_hp_trials,
        "nhamcs_binary_targets": binary_targets,
        "namcs_counts": na["split_audit"],
        "namcs_baselines_on_validate": na_baselines,
        "phenopacket_positive_only": {"supported_omims": pp_model["supported_omim_count"], "total_cases": pp_model["total_case_count"]},
        "train_duration_s": round(time.perf_counter() - t_start, 2),
        "peak_rss_mb": round(proc.memory_info().rss / 1048576.0, 2),
    }
    write_clean_json(art / "manifests" / "v5_0_c_training_summary.json", train_summary)
    print(json.dumps({
        "ddxplus_mixed_parent_nb": {"top1": ddx_baselines["mixed_parent_gated_nb"]["top1"], "macro_f1": ddx_baselines["mixed_parent_gated_nb"]["macro_f1"], "nll": cal_mnb["methods"]["temperature_scaled"]["nll"], "ece": cal_mnb["methods"]["temperature_scaled"]["ece_15bins"]},
        "ddxplus_lightgbm_120k": {"top1": ddx_baselines["lightgbm_40trees_120k"]["top1"], "macro_f1": ddx_baselines["lightgbm_40trees_120k"]["macro_f1"]},
        "nhamcs_logreg": {"top1": nh_baselines["nhamcs_logreg_unweighted"]["top1"], "macro_f1": nh_baselines["nhamcs_logreg_unweighted"]["macro_f1"], "auroc": nh_baselines["nhamcs_logreg_unweighted"]["macro_auroc_ovr"]},
        "nhamcs_binary_targets": binary_targets,
        "phenopacket_omims": pp_model["supported_omim_count"],
        "train_duration_s": train_summary["train_duration_s"],
        "peak_rss_mb": train_summary["peak_rss_mb"],
    }, indent=2))


if __name__ == "__main__":
    main()
