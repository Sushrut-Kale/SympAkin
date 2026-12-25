"""Stage 21a: Unified Offline Probabilistic Research Inference Engine & Confirmation-First Contract (Sections 44-48)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from ml.probabilistic_expansion.bayesian_model import SparseBernoulliNB, stable_log_posterior
from ml.probabilistic_expansion.categorical_model import MixedParentGatedDDXPlusNB
from ml.probabilistic_expansion.configuration import load_v5_0_c_config, sha256_file
from ml.probabilistic_expansion.label_harmonizer import NAMCS_CODE_DESCRIPTIONS, NHAMCS_CODE_DESCRIPTIONS
from ml.probabilistic_expansion.missingness_model import filter_and_partition_evidence
from ml.probabilistic_expansion.schemas import (
    ConditionalPhenotypeProfile,
    PriorSemanticsType,
    ProbabilisticCandidateResult,
    ProbabilisticInferenceResponse,
)
from ml.probabilistic_expansion.uncertainty import compute_single_uncertainty


class ProbabilisticResearchEngine:
    """Offline research-only inference engine strictly preserving V3.1, confirmation-first, license isolation & safety notice."""

    def __init__(self, model_id: str, cfg: dict[str, Any] | None = None, verify_checksums: bool = True) -> None:
        self.cfg = cfg or load_v5_0_c_config()
        self.art_dir = Path(self.cfg["artifacts_dir"])
        reg_p = self.art_dir / "registry" / "PROBABILISTIC_MODEL_REGISTRY.json"
        if not reg_p.is_file():
            raise FileNotFoundError(f"Missing model registry: {reg_p}")
        self.registry = json.loads(reg_p.read_text(encoding="utf-8"))
        self.entry = next((m for m in self.registry["models"] if m["model_id"] == model_id), None)
        if not self.entry:
            raise KeyError(f"Unknown probabilistic model_id: {model_id}")

        self.model_id = model_id
        self.license_profile = str(self.entry["license"])
        if self.license_profile == "unverified_quarantine":
            raise PermissionError("Quarantined model cannot be loaded.")
        self.temperature = float(self.entry.get("calibrated_temperature", 1.0))
        self.prior_semantics = PriorSemanticsType(self.entry["prior_semantics"])
        models_dir = self.art_dir / "models"

        if model_id == "phenopacket_conditional_phenotype_v5c":
            pp_path = models_dir / "phenopacket_conditional_phenotype_v5c.json"
            if verify_checksums and sha256_file(pp_path) != self.entry["artifact_checksums"]["profile_json_sha256"]:
                raise ValueError("Checksum mismatch for phenopacket phenotype model!")
            self.phenotype_data = json.loads(pp_path.read_text(encoding="utf-8"))
            self.model = None
        elif model_id == "ddxplus_mixed_parent_nb_v5c":
            sha = self.entry["artifact_checksums"]["weights_sha256"] if verify_checksums else None
            self.model = MixedParentGatedDDXPlusNB.load(models_dir, model_id, verify_sha=sha)
            ddx_meta = json.loads(Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json").read_text(encoding="utf-8"))
            self.class_names = {d["disease_id"]: d["canonical_name"] for d in ddx_meta["diseases"]}
        elif self.entry["model_family"] == "SparseBernoulliNB":
            sha = self.entry["artifact_checksums"]["weights_sha256"] if verify_checksums else None
            self.model = SparseBernoulliNB.load(models_dir, model_id, verify_sha=sha)
            desc = NHAMCS_CODE_DESCRIPTIONS if "nhamcs" in model_id else NAMCS_CODE_DESCRIPTIONS
            self.class_names = {c: desc.get(c, c) for c in self.model.classes}
        else:
            raise ValueError(f"Inference loader not configured for model family: {self.entry['model_family']}")

    def query_conditional_phenotype(self, omim_id: str) -> ConditionalPhenotypeProfile:
        """Strictly return conditional P(HP | OMIM, observed); blocks any P(d|x) claim."""
        if self.model_id != "phenopacket_conditional_phenotype_v5c":
            raise TypeError("Conditional phenotype query only valid for phenopacket_conditional_phenotype_v5c")
        prof = self.phenotype_data["profiles"].get(omim_id)
        if not prof:
            raise KeyError(f"Unsupported OMIM ID in positive-only phenotype estimator: {omim_id}")
        return ConditionalPhenotypeProfile(
            model_id=self.model_id,
            omim_id=omim_id,
            disease_name=omim_id,
            case_count=int(prof["case_count"]),
            features=prof["features"][:25],
            limitations=[
                "Positive-only case series without general non-disease controls; CANNOT output P(disease | symptoms).",
                "Conditional frequency denominator strictly includes explicit PRESENT + ABSENT HPO observations.",
            ],
        )

    def predict(
        self,
        evidence_items: list[dict[str, Any]],
        age: float | None = None,
        sex: str | None = None,
        top_k: int = 5,
        use_uniform_prior: bool = False,
        request_license_profile: str = "unrestricted",
    ) -> ProbabilisticInferenceResponse:
        t0 = time.perf_counter()
        if request_license_profile == "unverified_quarantine" or (request_license_profile == "unrestricted" and self.license_profile != "unrestricted"):
            raise PermissionError("License isolation violation.")
        if self.model_id == "phenopacket_conditional_phenotype_v5c":
            raise ValueError("BLOCKED: Positive-only phenopacket estimator cannot compute disease probabilities P(d|x); use query_conditional_phenotype().")

        part = filter_and_partition_evidence(evidence_items, allowed_license=request_license_profile)
        pres = part["present"]
        abss = part["absent"]
        rej_n = len(part["rejected_unconfirmed"])

        if self.model_id == "ddxplus_mixed_parent_nb_v5c":
            obs: dict[str, str] = {}
            supported_hits = 0
            for it in pres:
                key = f"{it.evidence_id}@{it.value_token}" if it.value_token else it.evidence_id
                if it.evidence_id in self.model.base_to_idx:
                    obs[key] = "PRESENT"
                    supported_hits += 1
            for it in abss:
                if it.evidence_id in self.model.base_to_idx:
                    obs[it.evidence_id] = "ABSENT"
                    supported_hits += 1
            sm = 1 if str(sex or "").upper() in ("M", "MALE") else (0 if str(sex or "").upper() in ("F", "FEMALE") else None)
            lp = self.model.predict_log_scores_observed(obs, age=age, sex_m=sm, use_uniform_prior=use_uniform_prior)
            probs = stable_log_posterior(lp, temperature=self.temperature)
        else:
            f_to_j = {f: j for j, f in enumerate(self.model.feature_names)}
            p_idx, a_idx = [], []
            for it in pres:
                fn = f"rfv::{it.evidence_id}" if f"rfv::{it.evidence_id}" in f_to_j else it.evidence_id
                if fn in f_to_j:
                    p_idx.append(f_to_j[fn])
            for it in abss:
                fn = f"rfv::{it.evidence_id}" if f"rfv::{it.evidence_id}" in f_to_j else it.evidence_id
                if fn in f_to_j:
                    a_idx.append(f_to_j[fn])
            if age is not None and not np.isnan(age):
                b = int(np.clip(np.searchsorted([5.0, 18.0, 40.0, 65.0], float(age), side="right"), 0, 5))
                if f"age_bin_{b}" in f_to_j:
                    p_idx.append(f_to_j[f"age_bin_{b}"])
            if sex:
                su = str(sex).upper()
                sf = "sex_m" if su in ("M", "MALE") else ("sex_f" if su in ("F", "FEMALE") else "sex_other")
                if sf in f_to_j:
                    p_idx.append(f_to_j[sf])
            supported_hits = len(p_idx) + len(a_idx)
            lp = self.model.predict_log_scores_observed(p_idx, a_idx, use_uniform_prior=use_uniform_prior)
            probs = stable_log_posterior(lp, temperature=self.temperature)

        uncal_probs = stable_log_posterior(lp, temperature=1.0)
        unc = compute_single_uncertainty(probs)
        cp = self.cfg.get("calibration_params", {})
        abstained = (
            supported_hits == 0
            or unc["max_probability"] < float(cp.get("abstention_min_max_prob", 0.40))
            or unc["entropy"] > float(cp.get("abstention_max_entropy", 2.20))
            or unc["margin_top1_top2"] < float(cp.get("abstention_min_margin", 0.12))
        )
        open_status = "UNSUPPORTED_OR_EMPTY_EVIDENCE" if supported_hits == 0 else ("HIGH_UNCERTAINTY_ABSTAIN" if abstained else "CLOSED_SET_CONFIDENT")
        reason = open_status if abstained else None

        order = np.argsort(-probs)[: max(1, int(top_k))]
        cands = [
            ProbabilisticCandidateResult(
                class_id=self.model.classes[int(idx)],
                class_name=self.class_names.get(self.model.classes[int(idx)], self.model.classes[int(idx)]),
                probability=round(float(probs[int(idx)]), 6),
                uncalibrated_probability=round(float(uncal_probs[int(idx)]), 6),
                score_semantics="CLOSED_SET_SOURCE_SPECIFIC_PROBABILITY_NOT_POPULATION_PREVALENCE",
                prior_semantics=PriorSemanticsType.RESEARCH_UNIFORM_ASSUMPTION if use_uniform_prior else self.prior_semantics,
                matched_evidence_count=len(pres),
                explicit_absent_count=len(abss),
                limitations=[
                    str(self.entry["known_limitations"][0]) if self.entry.get("known_limitations") else "Research-only model",
                    "Not clinically validated; safety screening remains independent.",
                ],
            )
            for idx in order
        ]
        return ProbabilisticInferenceResponse(
            model_id=self.model_id,
            model_version=str(self.entry["model_version"]),
            task_id=str(self.entry["prediction_task"]),
            license_profile=self.license_profile,
            activation_status="RESEARCH_ONLY_DEVELOPMENT_NOT_ACTIVATED",
            abstained=bool(abstained),
            abstention_reason=reason,
            open_set_status=open_status,
            entropy=unc["entropy"],
            max_probability=unc["max_probability"],
            margin_top1_top2=unc["margin_top1_top2"],
            prior_semantics=PriorSemanticsType.RESEARCH_UNIFORM_ASSUMPTION if use_uniform_prior else self.prior_semantics,
            observed_present_count=len(pres),
            observed_absent_count=len(abss),
            rejected_unconfirmed_count=rej_n,
            safety_notice="INDEPENDENT_SAFETY_SCREENER_UNMODIFIED_RESEARCH_ONLY_PROBABILITIES",
            candidates=cands,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
