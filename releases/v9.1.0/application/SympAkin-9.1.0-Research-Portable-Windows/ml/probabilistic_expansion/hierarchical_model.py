"""Stage 13d: Hierarchical Partial-Pooling Bayesian Shrinkage Model (Section 27 I)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from ml.probabilistic_expansion.bayesian_model import EPS, stable_log_posterior
from ml.probabilistic_expansion.configuration import sha256_file
from ml.probabilistic_expansion.prior_estimator import estimate_source_class_priors
from ml.probabilistic_expansion.schemas import PriorSemanticsType


class HierarchicalShrunkNB:
    """Partial-pooling Bayesian Naive Bayes shrinking disease conditional likelihoods toward global/group base rates."""

    def __init__(
        self,
        classes: list[str],
        log_prior: np.ndarray,
        log_uniform_prior: np.ndarray,
        p_shrunk: np.ndarray,
        shrinkage_lambda: float,
        prior_semantics: PriorSemanticsType,
    ) -> None:
        self.classes = list(classes)
        self.log_prior = np.asarray(log_prior, dtype=np.float64)
        self.log_uniform_prior = np.asarray(log_uniform_prior, dtype=np.float64)
        self.p = np.clip(np.asarray(p_shrunk, dtype=np.float64), EPS, 1.0 - EPS)
        self.log_p = np.log(self.p)
        self.log_1mp = np.log(1.0 - self.p)
        self.shrinkage_lambda = float(shrinkage_lambda)
        self.prior_semantics = prior_semantics

    @classmethod
    def fit(
        cls,
        X_train: sparse.csr_matrix,
        y_train: np.ndarray,
        classes: list[str],
        group_ids: list[str] | None = None,
        shrinkage_lambda: float = 10.0,
        prior_semantics: PriorSemanticsType = PriorSemanticsType.CLINICAL_ENCOUNTER_FREQUENCY,
    ) -> "HierarchicalShrunkNB":
        k = len(classes)
        n_tot, n_feat = X_train.shape
        pri = estimate_source_class_priors(y_train, k, alpha=1.0, prior_semantics=prior_semantics)
        X_bin = (X_train > 0).astype(np.float64)
        global_rate = np.clip((np.asarray(X_bin.sum(axis=0)).ravel() + 0.5) / (float(n_tot) + 1.0), EPS, 1.0 - EPS)

        # Group-level hyper-priors (clinical specialty pools when supplied)
        g_rates: dict[str, np.ndarray] = {}
        if group_ids and len(group_ids) == k:
            g_arr = np.asarray(group_ids)
            for g in set(group_ids):
                cls_in_g = np.where(g_arr == g)[0]
                rmask = np.isin(y_train, cls_in_g)
                ng = float(np.sum(rmask))
                if ng > 0:
                    g_rates[g] = np.clip((np.asarray(X_bin[rmask].sum(axis=0)).ravel() + 2.0 * global_rate) / (ng + 2.0), EPS, 1.0 - EPS)
                else:
                    g_rates[g] = global_rate

        p_shrunk = np.zeros((n_feat, k), dtype=np.float64)
        for c in range(k):
            mask = y_train == c
            n_c = float(np.sum(mask))
            sums = np.asarray(X_bin[mask].sum(axis=0)).ravel()
            hyper = g_rates.get(group_ids[c], global_rate) if (group_ids and len(group_ids) == k) else global_rate
            p_shrunk[:, c] = (sums + shrinkage_lambda * hyper) / (n_c + shrinkage_lambda)

        return cls(
            classes=classes,
            log_prior=pri["log_empirical_probs"],
            log_uniform_prior=pri["log_uniform_assumption_probs"],
            p_shrunk=p_shrunk,
            shrinkage_lambda=shrinkage_lambda,
            prior_semantics=prior_semantics,
        )

    def predict_log_scores_matrix(self, X: sparse.csr_matrix, use_uniform_prior: bool = False) -> np.ndarray:
        lp = self.log_uniform_prior if use_uniform_prior else self.log_prior
        X_bin = (X > 0).astype(np.float64)
        log_odds = self.log_p - self.log_1mp
        base = np.sum(self.log_1mp, axis=0) + lp
        return np.asarray(X_bin @ log_odds, dtype=np.float64) + base[None, :]

    def predict_proba(self, X: sparse.csr_matrix, temperature: float = 1.0, use_uniform_prior: bool = False) -> np.ndarray:
        return stable_log_posterior(self.predict_log_scores_matrix(X, use_uniform_prior=use_uniform_prior), temperature=temperature)

    def save(self, out_dir: Path, model_id: str) -> dict[str, Any]:
        out_dir.mkdir(parents=True, exist_ok=True)
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        np.savez(npz_p, log_prior=self.log_prior, log_uniform_prior=self.log_uniform_prior, p_shrunk=self.p)
        meta = {
            "model_id": model_id,
            "model_type": "HierarchicalShrunkNB",
            "classes": self.classes,
            "shrinkage_lambda": self.shrinkage_lambda,
            "prior_semantics": self.prior_semantics.value,
            "weights_sha256": sha256_file(npz_p),
        }
        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"weights_path": str(npz_p), "meta_path": str(meta_p), "weights_sha256": meta["weights_sha256"], "meta_sha256": sha256_file(meta_p)}
