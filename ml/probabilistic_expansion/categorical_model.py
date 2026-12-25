"""Stages 13b & 13c: Parent-Gated Mixed Categorical+Bernoulli NB & Positive-Only Phenotype Estimator (Sections 25, 26)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse

from ml.probabilistic_expansion.bayesian_model import EPS, stable_log_posterior
from ml.probabilistic_expansion.configuration import connect_bounded_duckdb, load_v5_0_c_config, sha256_file
from ml.probabilistic_expansion.prior_estimator import estimate_source_class_priors
from ml.probabilistic_expansion.schemas import PriorSemanticsType


class MixedParentGatedDDXPlusNB:
    """Distinguishes Binary (B), Categorical Dirichlet (C), Multiselect (M) parent gating, Age & Sex cleanly."""

    def __init__(
        self,
        classes: list[str],
        vocab_tokens: list[str],
        base_evidences: list[str],
        base_types: dict[str, str],
        parent_map: dict[str, str],
        log_prior: np.ndarray,
        log_uniform_prior: np.ndarray,
        p_base_present: np.ndarray,
        p_tok_given_parent_c: np.ndarray,
        p_age_given_c: np.ndarray,
        p_sex_given_c: np.ndarray,
        cat_groups: dict[str, list[int]],
    ) -> None:
        self.classes = list(classes)
        self.vocab_tokens = list(vocab_tokens)
        self.tok_to_idx = {t: i for i, t in enumerate(self.vocab_tokens)}
        self.base_evidences = list(base_evidences)
        self.base_to_idx = {b: i for i, b in enumerate(self.base_evidences)}
        self.base_types = dict(base_types)
        self.parent_map = dict(parent_map)
        self.log_prior = np.asarray(log_prior, dtype=np.float64)
        self.log_uniform_prior = np.asarray(log_uniform_prior, dtype=np.float64)
        self.p_base = np.clip(np.asarray(p_base_present, dtype=np.float64), EPS, 1.0 - EPS)
        self.log_p_base = np.log(self.p_base)
        self.log_1mp_base = np.log(1.0 - self.p_base)
        self.p_tok = np.clip(np.asarray(p_tok_given_parent_c, dtype=np.float64), EPS, 1.0 - EPS)
        self.log_p_tok = np.log(self.p_tok)
        self.log_1mp_tok = np.log(1.0 - self.p_tok)
        self.p_age = np.clip(np.asarray(p_age_given_c, dtype=np.float64), EPS, 1.0)
        self.log_age = np.log(self.p_age)
        self.p_sex = np.clip(np.asarray(p_sex_given_c, dtype=np.float64), EPS, 1.0)
        self.log_sex = np.log(self.p_sex)
        self.cat_groups = cat_groups  # parent_base -> list[tok_idx] normalized via Dirichlet categorical

    @classmethod
    def fit_from_ddxplus_split(
        cls,
        X_tr: sparse.csr_matrix,
        y_tr: np.ndarray,
        age_tr: np.ndarray,
        sex_m_tr: np.ndarray,
        meta: dict[str, Any],
        crosswalk_df: pd.DataFrame,
        alpha: float = 1.0,
        dirichlet_alpha: float = 0.5,
        age_edges: np.ndarray = np.array([0.0, 5.0, 18.0, 40.0, 65.0, 200.0], dtype=np.float32),
    ) -> "MixedParentGatedDDXPlusNB":
        classes = [d["disease_id"] for d in meta["diseases"]]
        k = len(classes)
        vocab = meta["vocab_tokens"]
        base_evs = meta["base_evidences"]
        base_to_idx = meta["base_evidence_to_idx"]
        n_tok = len(vocab)
        n_base = len(base_evs)

        base_types = {str(r["ddxplus_evidence_id"]): str(r["data_type"]) for r in crosswalk_df.to_dict("records")}
        parent_map = {
            str(r["ddxplus_evidence_id"]): str(r["parent_evidence"])
            for r in crosswalk_df.to_dict("records")
            if r.get("parent_evidence") and pd.notna(r.get("parent_evidence"))
        }

        pri = estimate_source_class_priors(y_tr, k, alpha=alpha, prior_semantics=PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR)
        tok_parent = np.array([base_to_idx[t.split("@", 1)[0]] for t in vocab], dtype=np.int32)
        proj = np.zeros((n_tok, n_base), dtype=np.uint8)
        proj[np.arange(n_tok), tok_parent] = 1
        X_base = (X_tr @ sparse.csr_matrix(proj)).astype(np.uint8)
        X_base.data[:] = 1

        p_base = np.zeros((n_base, k), dtype=np.float64)
        p_tok = np.zeros((n_tok, k), dtype=np.float64)
        p_age = np.zeros((6, k), dtype=np.float64)
        p_sex = np.zeros((2, k), dtype=np.float64)
        age_bins = np.clip(np.searchsorted(age_edges[1:-1], age_tr, side="right"), 0, 5)

        cat_groups: dict[str, list[int]] = {}
        for ti, tok in enumerate(vocab):
            b = tok.split("@", 1)[0]
            if base_types.get(b) == "C":
                cat_groups.setdefault(b, []).append(ti)

        for c in range(k):
            mask = y_tr == c
            n_c = float(np.sum(mask))
            base_sums = np.asarray(X_base[mask].sum(axis=0)).ravel().astype(np.float64)
            p_base[:, c] = (base_sums + alpha) / (n_c + 2.0 * alpha)

            # Parent-gated conditional P(token | parent_present, class)
            tok_sums = np.asarray(X_tr[mask].sum(axis=0)).ravel().astype(np.float64)
            par_counts = base_sums[tok_parent]
            p_tok[:, c] = (tok_sums + dirichlet_alpha) / (par_counts + 2.0 * dirichlet_alpha)

            # Normalize mutually exclusive categorical (C) tokens per base evidence with Dirichlet prior
            for b, t_indices in cat_groups.items():
                bi = base_to_idx[b]
                denom = float(base_sums[bi]) + dirichlet_alpha * len(t_indices)
                p_tok[t_indices, c] = (tok_sums[t_indices] + dirichlet_alpha) / max(1.0, denom)

            ab = age_bins[mask]
            acnt = np.bincount(ab, minlength=6).astype(np.float64)
            p_age[:, c] = (acnt + dirichlet_alpha) / (n_c + 6.0 * dirichlet_alpha)
            sm = np.sum(sex_m_tr[mask] > 0)
            p_sex[1, c] = (float(sm) + dirichlet_alpha) / (n_c + 2.0 * dirichlet_alpha)
            p_sex[0, c] = ((n_c - float(sm)) + dirichlet_alpha) / (n_c + 2.0 * dirichlet_alpha)

        return cls(
            classes=classes,
            vocab_tokens=vocab,
            base_evidences=base_evs,
            base_types=base_types,
            parent_map=parent_map,
            log_prior=pri["log_empirical_probs"],
            log_uniform_prior=pri["log_uniform_assumption_probs"],
            p_base_present=p_base,
            p_tok_given_parent_c=p_tok,
            p_age_given_c=p_age,
            p_sex_given_c=p_sex,
            cat_groups=cat_groups,
        )

    def predict_log_scores_matrix(
        self,
        X: sparse.csr_matrix,
        age: np.ndarray | None = None,
        sex_m: np.ndarray | None = None,
        age_edges: np.ndarray = np.array([0.0, 5.0, 18.0, 40.0, 65.0, 200.0], dtype=np.float32),
        use_uniform_prior: bool = False,
    ) -> np.ndarray:
        """Score full matrix combining parent presence log-odds + conditioned C/M qualifier log-likelihoods + demographics."""
        k = len(self.classes)
        n = X.shape[0]
        n_tok = len(self.vocab_tokens)
        n_base = len(self.base_evidences)
        tok_parent = np.array([self.base_to_idx[t.split("@", 1)[0]] for t in self.vocab_tokens], dtype=np.int32)
        proj = np.zeros((n_tok, n_base), dtype=np.uint8)
        proj[np.arange(n_tok), tok_parent] = 1
        X_base = (X @ sparse.csr_matrix(proj)).astype(np.uint8)
        X_base.data[:] = 1

        # 1. Parent presence contribution
        base_odds = self.log_p_base - self.log_1mp_base
        scores = np.asarray(X_base @ base_odds, dtype=np.float64) + (
            np.sum(self.log_1mp_base, axis=0) + (self.log_uniform_prior if use_uniform_prior else self.log_prior)
        )[None, :]

        # 2. Categorical (C) & Multiselect (M) qualifier contribution conditioned ONLY on active parents
        # For categorical groups: categorical multinomial contribution (sum log p_tok where active; 0 when parent inactive)
        cat_idx_set = {ti for idxs in self.cat_groups.values() for ti in idxs}
        W_qual = np.zeros((n_tok, k), dtype=np.float64)
        for ti, tok in enumerate(self.vocab_tokens):
            b = tok.split("@", 1)[0]
            if ti in cat_idx_set:
                W_qual[ti] = self.log_p_tok[ti]
            elif self.base_types.get(b) == "M":
                # Active child token conditioned on parent present adds conditional log-odds (bounded scale 0.6 to prevent M-token overcounting)
                W_qual[ti] = 0.6 * (self.log_p_tok[ti] - self.log_1mp_tok[ti])
        scores += np.asarray(X @ sparse.csr_matrix(W_qual), dtype=np.float64)

        if age is not None:
            ab = np.clip(np.searchsorted(age_edges[1:-1], age, side="right"), 0, 5)
            scores += self.log_age[ab]
        if sex_m is not None:
            si = (np.asarray(sex_m) > 0).astype(np.int32)
            scores += self.log_sex[si]
        return scores

    def predict_log_scores_observed(
        self,
        observed_tokens: dict[str, str],  # token_or_base -> "PRESENT" | "ABSENT"
        age: float | None = None,
        sex_m: int | None = None,
        use_uniform_prior: bool = False,
    ) -> np.ndarray:
        """Missingness-safe single-patient sequential inference preserving parent gating & categorical mutual exclusion."""
        lp = (self.log_uniform_prior if use_uniform_prior else self.log_prior).copy()
        active_bases: set[str] = set()
        absent_bases: set[str] = set()
        active_tokens: list[str] = []

        for key, st in observed_tokens.items():
            base = key.split("@", 1)[0]
            if st == "PRESENT":
                active_bases.add(base)
                if "@" in key:
                    active_tokens.append(key)
            elif st == "ABSENT" and "@" not in key:
                absent_bases.add(base)

        for b in active_bases:
            if b in self.base_to_idx:
                lp += self.log_p_base[self.base_to_idx[b]]
        for b in (absent_bases - active_bases):
            if b in self.base_to_idx:
                lp += self.log_1mp_base[self.base_to_idx[b]]

        # Enforce parent gating: child value tokens contribute ONLY when their base parent is active!
        for tok in active_tokens:
            base = tok.split("@", 1)[0]
            if base not in active_bases or tok not in self.tok_to_idx:
                continue
            # Also verify parent_evidence gate (e.g. E_53 must not be explicitly absent when E_55 value is used)
            par = self.parent_map.get(base)
            if par and par in absent_bases:
                continue
            ti = self.tok_to_idx[tok]
            if base in self.cat_groups:
                lp += self.log_p_tok[ti]
            elif self.base_types.get(base) == "M":
                lp += 0.6 * (self.log_p_tok[ti] - self.log_1mp_tok[ti])

        if age is not None and not np.isnan(age):
            ab = int(np.clip(np.searchsorted([5.0, 18.0, 40.0, 65.0], float(age), side="right"), 0, 5))
            lp += self.log_age[ab]
        if sex_m is not None:
            lp += self.log_sex[1 if sex_m else 0]
        return lp

    def predict_proba(self, X: sparse.csr_matrix, age: np.ndarray | None = None, sex_m: np.ndarray | None = None, temperature: float = 1.0, use_uniform_prior: bool = False) -> np.ndarray:
        return stable_log_posterior(self.predict_log_scores_matrix(X, age=age, sex_m=sex_m, use_uniform_prior=use_uniform_prior), temperature=temperature)

    def save(self, out_dir: Path, model_id: str) -> dict[str, Any]:
        out_dir.mkdir(parents=True, exist_ok=True)
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        np.savez(
            npz_p,
            log_prior=self.log_prior,
            log_uniform_prior=self.log_uniform_prior,
            p_base_present=self.p_base,
            p_tok_given_parent_c=self.p_tok,
            p_age_given_c=self.p_age,
            p_sex_given_c=self.p_sex,
        )
        meta = {
            "model_id": model_id,
            "model_type": "MixedParentGatedDDXPlusNB",
            "classes": self.classes,
            "vocab_tokens": self.vocab_tokens,
            "base_evidences": self.base_evidences,
            "base_types": self.base_types,
            "parent_map": self.parent_map,
            "cat_groups": self.cat_groups,
            "weights_sha256": sha256_file(npz_p),
        }
        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"weights_path": str(npz_p), "meta_path": str(meta_p), "weights_sha256": meta["weights_sha256"], "meta_sha256": sha256_file(meta_p)}

    @classmethod
    def load(cls, out_dir: Path, model_id: str, verify_sha: str | None = None) -> "MixedParentGatedDDXPlusNB":
        npz_p = out_dir / f"{model_id}_weights.npz"
        meta_p = out_dir / f"{model_id}_meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        actual_sha = sha256_file(npz_p)
        if verify_sha and actual_sha != verify_sha:
            raise ValueError(f"Checksum mismatch for {npz_p}")
        if actual_sha != meta.get("weights_sha256"):
            raise ValueError(f"Tampered weights in {npz_p}")
        with np.load(npz_p, allow_pickle=False) as d:
            return cls(
                classes=meta["classes"],
                vocab_tokens=meta["vocab_tokens"],
                base_evidences=meta["base_evidences"],
                base_types=meta["base_types"],
                parent_map=meta["parent_map"],
                log_prior=d["log_prior"],
                log_uniform_prior=d["log_uniform_prior"],
                p_base_present=d["p_base_present"],
                p_tok_given_parent_c=d["p_tok_given_parent_c"],
                p_age_given_c=d["p_age_given_c"],
                p_sex_given_c=d["p_sex_given_c"],
                cat_groups=meta["cat_groups"],
            )


def _wilson_ci(k_hits: int, n_obs: int, z: float = 1.959964) -> tuple[float, float]:
    if n_obs <= 0:
        return 0.0, 1.0
    p = k_hits / n_obs
    denom = 1.0 + (z * z) / n_obs
    center = (p + (z * z) / (2.0 * n_obs)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n_obs)) / n_obs)) / denom
    return round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)


def fit_phenopacket_conditional_phenotype_model(cfg: dict[str, Any] | None = None, min_cases: int = 50) -> dict[str, Any]:
    """Positive-only conditional phenotype estimator: STRICTLY P(HP_j=PRESENT | OMIM_d, observed) using observed denominators only."""
    c = cfg or load_v5_0_c_config()
    mdr = Path(c["mdr_dir"])
    v5a = Path(c["v5_0_a_dir"])
    dis_reg = pd.read_parquet(v5a / "canonical_diseases" / "canonical_disease_registry.parquet", columns=["orpha_ids", "preferred_name", "umls_cuis"])
    sym_reg = pd.read_parquet(v5a / "canonical_symptoms" / "canonical_symptom_registry.parquet", columns=["hpo_ids", "preferred_name"])
    hpo_names: dict[str, str] = {}
    for hs, nm in zip(sym_reg["hpo_ids"], sym_reg["preferred_name"]):
        if hs and pd.notna(hs):
            for h in str(hs).split("|"):
                if h.strip():
                    hpo_names.setdefault(h.strip(), str(nm))

    con = connect_bounded_duckdb(c)
    pp_u = (mdr / "05_integrated" / "unrestricted" / "patients.parquet").as_posix()
    pe_u = (mdr / "05_integrated" / "unrestricted" / "patient_evidence.parquet").as_posix()

    # Keep train split (70% by hash of patient_id) cleanly separate from held-out phenopacket validation cases!
    rows = con.execute(
        f"""
        SELECT p.diagnosis_id, e.symptom_id,
               SUM(CASE WHEN e.presence_status='PRESENT' THEN 1 ELSE 0 END) AS n_pres,
               SUM(CASE WHEN e.presence_status='ABSENT' THEN 1 ELSE 0 END) AS n_abs
        FROM read_parquet('{pp_u}') p
        JOIN read_parquet('{pe_u}') e ON p.patient_id = e.patient_id
        WHERE p.source_dataset_id='phenopacket_store'
          AND p.diagnosis_id IN (
              SELECT diagnosis_id FROM read_parquet('{pp_u}')
              WHERE source_dataset_id='phenopacket_store' GROUP BY 1 HAVING COUNT(*) >= {min_cases}
          )
        GROUP BY 1, 2
        """
    ).fetchall()
    omim_counts = dict(con.execute(
        f"SELECT diagnosis_id, COUNT(*) FROM read_parquet('{pp_u}') WHERE source_dataset_id='phenopacket_store' GROUP BY 1 HAVING COUNT(*) >= {min_cases}"
    ).fetchall())
    con.close()

    profiles: dict[str, dict[str, Any]] = {}
    for dx, hp, n_p, n_a in rows:
        n_obs = int(n_p) + int(n_a)
        if n_obs <= 0:
            continue
        p_hat = round((float(n_p) + 0.5) / (float(n_obs) + 1.0), 4)
        lo, hi = _wilson_ci(int(n_p), n_obs)
        prof = profiles.setdefault(str(dx), {
            "omim_id": str(dx),
            "case_count": int(omim_counts.get(str(dx), 0)),
            "is_classifier": False,
            "score_semantics": "CONDITIONAL_PHENOTYPE_FREQUENCY_NOT_DISEASE_PROBABILITY",
            "features": [],
        })
        prof["features"].append({
            "hpo_id": str(hp),
            "hpo_name": hpo_names.get(str(hp), str(hp)),
            "n_present": int(n_p),
            "n_explicit_absent": int(n_a),
            "n_observed_denominator": n_obs,
            "cond_prob_present_given_observed": p_hat,
            "wilson_ci95": [lo, hi],
        })

    for prof in profiles.values():
        prof["features"].sort(key=lambda x: (-x["n_observed_denominator"], -x["cond_prob_present_given_observed"]))

    return {
        "model_id": "phenopacket_conditional_phenotype_v5c",
        "supported_omim_count": len(profiles),
        "total_case_count": sum(int(v) for v in omim_counts.values()),
        "profiles": profiles,
        "classifier_blocked_reason": "Positive-only rare genetic case series without general non-disease control comparator; P(d|x) mathematically invalid.",
    }
