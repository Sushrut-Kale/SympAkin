"""Stage 13a: Stable Log-Space Missingness-Safe Bernoulli Naive Bayes & Pickle-Free Serialization (Sections 24, 47)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from scipy.special import logsumexp

from ml.probabilistic_expansion.configuration import sha256_file
from ml.probabilistic_expansion.prior_estimator import estimate_source_class_priors
from ml.probabilistic_expansion.schemas import PriorSemanticsType

EPS = 1e-9


def stable_log_posterior(log_scores: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    scaled = np.asarray(log_scores, dtype=np.float64) / max(1e-4, float(temperature))
    lse = logsumexp(scaled, axis=-1, keepdims=True)
    return np.exp(scaled - lse)


class SparseBernoulliNB:
    """Missingness-aware log-space Naive Bayes where unasked/unknown features emit 0.0 NLL delta."""

    def __init__(
        self,
        classes: list[str],
        feature_names: list[str],
        log_prior: np.ndarray,
        log_uniform_prior: np.ndarray,
        p_feat_given_class: np.ndarray,
        prior_semantics: PriorSemanticsType,
        alpha: float = 1.0,
    ) -> None:
        self.classes = list(classes)
        self.feature_names = list(feature_names)
        self.log_prior = np.asarray(log_prior, dtype=np.float64)
        self.log_uniform_prior = np.asarray(log_uniform_prior, dtype=np.float64)
        self.p = np.clip(np.asarray(p_feat_given_class, dtype=np.float64), EPS, 1.0 - EPS)
        self.log_p = np.log(self.p)
        self.log_1mp = np.log(1.0 - self.p)
        self.prior_semantics = prior_semantics
        self.alpha = float(alpha)

    @classmethod
    def fit(
        cls,
        X_train: sparse.csr_matrix,
        y_train: np.ndarray,
        classes: list[str],
        feature_names: list[str],
        alpha: float = 1.0,
        prior_semantics: PriorSemanticsType = PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY,
        class_weight: str | None = None,
    ) -> "SparseBernoulliNB":
        k = len(classes)
        n_feat = X_train.shape[1]
        pri = estimate_source_class_priors(y_train, k, alpha=alpha, prior_semantics=prior_semantics)
        p_mat = np.zeros((n_feat, k), dtype=np.float64)
        X_bin = (X_train > 0).astype(np.float64)
        for c in range(k):
            mask = y_train == c
            n_c = float(np.sum(mask))
            sums = np.asarray(X_bin[mask].sum(axis=0)).ravel()
            p_mat[:, c] = (sums + alpha) / (n_c + 2.0 * alpha)
        lp = pri["log_uniform_assumption_probs"] if class_weight == "balanced" else pri["log_empirical_probs"]
        return cls(
            classes=classes,
            feature_names=feature_names,
            log_prior=lp,
            log_uniform_prior=pri["log_uniform_assumption_probs"],
            p_feat_given_class=p_mat,
            prior_semantics=prior_semantics,
            alpha=alpha,
        )

    def predict_log_scores_observed(
        self,
        present_idx: list[int],
        absent_idx: list[int],
        use_uniform_prior: bool = False,
    ) -> np.ndarray:
        """Missingness-safe per-patient scoring: unmentioned indices contribute 0.0 (never treated as absent!)."""
        lp = (self.log_uniform_prior if use_uniform_prior else self.log_prior).copy()
        for j in set(present_idx):
            if 0 <= j < len(self.feature_names):
                lp += self.log_p[j]
        for j in set(absent_idx):
            if 0 <= j < len(self.feature_names):
                lp += self.log_1mp[j]
        return lp

    def predict_log_scores_matrix(self, X: sparse.csr_matrix, use_uniform_prior: bool = False) -> np.ndarray:
        """Closed-set vector evaluation where matrix encodes active indicators."""
        lp = self.log_uniform_prior if use_uniform_prior else self.log_prior
        X_bin = (X > 0).astype(np.float64)
        # Sparse dot against log-odds + baseline sum(log_1mp) + prior
        log_odds = self.log_p - self.log_1mp
        base = np.sum(self.log_1mp, axis=0) + lp
        return np.asarray(X_bin @ log_odds, dtype=np.float64) + base[None, :]

    def predict_proba(self, X: sparse.csr_matrix, temperature: float = 1.0, use_uniform_prior: bool = False) -> np.ndarray:
        return stable_log_posterior(self.predict_log_scores_matrix(X, use_uniform_prior=use_uniform_prior), temperature=temperature)

    def save(self, out_dir: Path, model_id: str) -> dict[str, Any]:
        out_dir.mkdir(parents=True, exist_ok=True)
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        np.savez(
            npz_p,
            log_prior=self.log_prior,
            log_uniform_prior=self.log_uniform_prior,
            p_feat_given_class=self.p,
        )
        meta = {
            "model_id": model_id,
            "model_type": "SparseBernoulliNB",
            "classes": self.classes,
            "feature_names": self.feature_names,
            "prior_semantics": self.prior_semantics.value,
            "alpha": self.alpha,
            "weights_sha256": sha256_file(npz_p),
        }
        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"weights_path": str(npz_p), "meta_path": str(meta_p), "weights_sha256": meta["weights_sha256"], "meta_sha256": sha256_file(meta_p)}

    @classmethod
    def load(cls, out_dir: Path, model_id: str, verify_sha: str | None = None) -> "SparseBernoulliNB":
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        actual_sha = sha256_file(npz_p)
        if verify_sha and actual_sha != verify_sha:
            raise ValueError(f"Checksum mismatch for {npz_p}")
        if actual_sha != meta.get("weights_sha256"):
            raise ValueError(f"Tampered weights detected in {npz_p}")
        with np.load(npz_p, allow_pickle=False) as d:
            return cls(
                classes=meta["classes"],
                feature_names=meta["feature_names"],
                log_prior=d["log_prior"],
                log_uniform_prior=d["log_uniform_prior"],
                p_feat_given_class=d["p_feat_given_class"],
                prior_semantics=PriorSemanticsType(meta["prior_semantics"]),
                alpha=float(meta["alpha"]),
            )
