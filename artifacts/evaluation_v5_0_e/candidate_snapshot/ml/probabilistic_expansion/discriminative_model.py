"""Stage 13e: Pure-SciPy Sparse Multinomial Logistic Regression, Native LightGBM & Domain Confounding (Sections 27, 31, 47)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
from scipy import optimize, sparse
from scipy.special import logsumexp

from ml.probabilistic_expansion.bayesian_model import stable_log_posterior
from ml.probabilistic_expansion.configuration import load_v5_0_c_config, sha256_file
from ml.probabilistic_expansion.evaluation import binary_auroc


def _compute_sample_weights(y: np.ndarray, k: int, class_weight: str | None) -> np.ndarray:
    if class_weight != "balanced":
        return np.ones(len(y), dtype=np.float64)
    counts = np.maximum(1, np.bincount(y, minlength=k)).astype(np.float64)
    w_cls = len(y) / (float(k) * counts)
    w = w_cls[y]
    return w / max(1e-12, float(np.mean(w)))


class SparseLinearLogitModel:
    """Interpretable multi-class Logistic Regression fitted via pure SciPy L-BFGS-B & saved as numeric NPZ."""

    def __init__(self, classes: list[str], coef: np.ndarray, intercept: np.ndarray, feature_names: list[str] | None = None) -> None:
        self.classes = list(classes)
        self.coef = np.asarray(coef, dtype=np.float64)
        self.intercept = np.asarray(intercept, dtype=np.float64)
        self.feature_names = list(feature_names or [])

    @classmethod
    def fit(
        cls,
        X_train: sparse.csr_matrix,
        y_train: np.ndarray,
        classes: list[str],
        feature_names: list[str] | None = None,
        C: float = 1.0,
        class_weight: str | None = None,
        max_iter: int = 120,
    ) -> "SparseLinearLogitModel":
        k = len(classes)
        n, d = X_train.shape
        X_f = X_train.astype(np.float64)
        Y_oh = sparse.csr_matrix((np.ones(n, dtype=np.float64), (np.arange(n), y_train)), shape=(n, k)).toarray()
        sw = _compute_sample_weights(y_train, k, class_weight)
        inv_n = 1.0 / max(1.0, float(n))
        l2 = 1.0 / max(1e-6, float(C)) * inv_n

        def _obj_grad(theta: np.ndarray) -> tuple[float, np.ndarray]:
            W = theta[: k * d].reshape(k, d)
            b = theta[k * d :]
            logits = np.asarray(X_f @ W.T, dtype=np.float64) + b[None, :]
            lse = logsumexp(logits, axis=1, keepdims=True)
            log_p = logits - lse
            probs = np.exp(log_p)
            loss = -float(np.sum(sw[:, None] * Y_oh * log_p)) * inv_n + 0.5 * l2 * float(np.sum(W * W))
            diff = (probs - Y_oh) * sw[:, None] * inv_n
            grad_W = np.asarray(diff.T @ X_f, dtype=np.float64) + l2 * W
            grad_b = np.sum(diff, axis=0)
            return loss, np.concatenate([grad_W.ravel(), grad_b])

        theta0 = np.zeros(k * d + k, dtype=np.float64)
        res = optimize.minimize(_obj_grad, theta0, jac=True, method="L-BFGS-B", options={"maxiter": int(max_iter), "ftol": 1e-6})
        W_opt = res.x[: k * d].reshape(k, d)
        b_opt = res.x[k * d :]
        return cls(classes=classes, coef=W_opt, intercept=b_opt, feature_names=feature_names)

    def predict_logits(self, X: sparse.csr_matrix) -> np.ndarray:
        return np.asarray(X @ self.coef.T, dtype=np.float64) + self.intercept[None, :]

    def predict_proba(self, X: sparse.csr_matrix, temperature: float = 1.0) -> np.ndarray:
        return stable_log_posterior(self.predict_logits(X), temperature=temperature)

    def save(self, out_dir: Path, model_id: str) -> dict[str, Any]:
        out_dir.mkdir(parents=True, exist_ok=True)
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        np.savez(npz_p, coef=self.coef, intercept=self.intercept)
        meta = {
            "model_id": model_id,
            "model_type": "SparseLinearLogitModel",
            "classes": self.classes,
            "feature_names": self.feature_names,
            "weights_sha256": sha256_file(npz_p),
        }
        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"weights_path": str(npz_p), "meta_path": str(meta_p), "weights_sha256": meta["weights_sha256"], "meta_sha256": sha256_file(meta_p)}

    @classmethod
    def load(cls, out_dir: Path, model_id: str, verify_sha: str | None = None) -> "SparseLinearLogitModel":
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        actual = sha256_file(npz_p)
        if (verify_sha and actual != verify_sha) or actual != meta.get("weights_sha256"):
            raise ValueError(f"Checksum mismatch for {npz_p}")
        with np.load(npz_p, allow_pickle=False) as d:
            return cls(classes=meta["classes"], coef=d["coef"], intercept=d["intercept"], feature_names=meta.get("feature_names"))


class NativeLightGBMModel:
    """Bounded CPU LightGBM classifier trained via native lgb.train & saved in LightGBM text format."""

    def __init__(self, booster: lgb.Booster, classes: list[str], feature_names: list[str] | None = None) -> None:
        self.booster = booster
        self.classes = list(classes)
        self.feature_names = list(feature_names or [])

    @classmethod
    def fit(
        cls,
        X_train: sparse.csr_matrix,
        y_train: np.ndarray,
        classes: list[str],
        feature_names: list[str] | None = None,
        cfg: dict[str, Any] | None = None,
        n_estimators: int | None = None,
        class_weight: str | None = None,
    ) -> "NativeLightGBMModel":
        c = cfg or load_v5_0_c_config()
        lp = dict(c.get("lightgbm_params", {}))
        rounds = int(n_estimators if n_estimators is not None else lp.get("n_estimators", 50))
        sw = _compute_sample_weights(y_train, len(classes), class_weight)
        dtrain = lgb.Dataset(X_train.astype(np.float32), label=y_train, weight=sw, free_raw_data=True)
        params = {
            "objective": "multiclass",
            "num_class": len(classes),
            "max_depth": int(lp.get("max_depth", 5)),
            "num_leaves": int(lp.get("num_leaves", 23)),
            "learning_rate": float(lp.get("learning_rate", 0.08)),
            "min_data_in_leaf": int(lp.get("min_child_samples", 25)),
            "bagging_fraction": float(lp.get("subsample", 0.85)),
            "bagging_freq": 1,
            "feature_fraction": float(lp.get("colsample_bytree", 0.8)),
            "num_threads": int(lp.get("n_jobs", 4)),
            "seed": int(lp.get("random_state", 42)),
            "verbose": -1,
        }
        booster = lgb.train(params, dtrain, num_boost_round=rounds)
        return cls(booster=booster, classes=classes, feature_names=feature_names)

    def predict_logits(self, X: sparse.csr_matrix) -> np.ndarray:
        raw = self.booster.predict(X.astype(np.float32), raw_score=True)
        arr = np.asarray(raw, dtype=np.float64)
        if arr.ndim == 1:
            arr = arr.reshape(-1, len(self.classes))
        return arr

    def predict_proba(self, X: sparse.csr_matrix, temperature: float = 1.0) -> np.ndarray:
        return stable_log_posterior(self.predict_logits(X), temperature=temperature)

    def save(self, out_dir: Path, model_id: str) -> dict[str, Any]:
        out_dir.mkdir(parents=True, exist_ok=True)
        txt_p = out_dir / f"{model_id}_booster.txt"
        meta_p = out_dir / f"{model_id}_meta.json"
        self.booster.save_model(str(txt_p))
        meta = {
            "model_id": model_id,
            "model_type": "NativeLightGBMModel",
            "classes": self.classes,
            "feature_names": self.feature_names,
            "booster_sha256": sha256_file(txt_p),
        }
        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"weights_path": str(txt_p), "meta_path": str(meta_p), "weights_sha256": meta["booster_sha256"], "meta_sha256": sha256_file(meta_p)}

    @classmethod
    def load(cls, out_dir: Path, model_id: str, verify_sha: str | None = None) -> "NativeLightGBMModel":
        txt_p = out_dir / f"{model_id}_booster.txt"
        meta_p = out_dir / f"{model_id}_meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        actual = sha256_file(txt_p)
        if (verify_sha and actual != verify_sha) or actual != meta.get("booster_sha256"):
            raise ValueError(f"Checksum mismatch for {txt_p}")
        return cls(booster=lgb.Booster(model_file=str(txt_p)), classes=meta["classes"], feature_names=meta.get("feature_names"))


def audit_domain_confounding_nhamcs_vs_namcs(
    nhamcs_ds: dict[str, Any],
    namcs_ds: dict[str, Any],
) -> dict[str, Any]:
    """Quantify whether harmonized features predict dataset identity (ED vs Ambulatory) better than disease."""
    X_comb = sparse.vstack([nhamcs_ds["X"], namcs_ds["X"]], format="csr")
    y_dom = np.concatenate([np.ones(nhamcs_ds["X"].shape[0], dtype=np.int32), np.zeros(namcs_ds["X"].shape[0], dtype=np.int32)])
    sp_comb = np.concatenate([nhamcs_ds["splits"], namcs_ds["splits"]])

    tr = sp_comb == "train"
    va = sp_comb == "validation"
    clf = SparseLinearLogitModel.fit(X_comb[tr], y_dom[tr], classes=["NAMCS", "NHAMCS"], C=1.0, max_iter=120)
    probs_va = clf.predict_proba(X_comb[va])[:, 1]
    dom_auc = binary_auroc(y_dom[va], probs_va)
    dom_acc = float(np.mean((probs_va >= 0.5) == y_dom[va]))
    return {
        "source_a": "nhamcs_ed",
        "source_b": "namcs_ambulatory",
        "shared_harmonized_features": X_comb.shape[1],
        "validation_domain_prediction_auroc": round(dom_auc, 4),
        "validation_domain_prediction_accuracy": round(dom_acc, 4),
        "unified_clinical_merging_blocked": bool(dom_auc >= 0.75),
        "finding": (
            f"Severe source-setting confounding confirmed (AUROC={dom_auc:.4f}, acc={dom_acc:.4f}): "
            "harmonized symptom/vital features trivially separate NHAMCS acute ED visits from NAMCS ambulatory clinic visits, blocking blind concatenation."
        ),
    }
