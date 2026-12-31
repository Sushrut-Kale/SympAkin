"""V5.0-C Probabilistic Model Adapters (DDXPlus Mixed/LogReg/LGBM, NHAMCS ED, NAMCS Ambulatory) (Sections 17-19)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from backend.app.reasoning.artifact_loader import BoundedRuntimeArtifactManager
from backend.app.reasoning.disease_identity import resolve_disease_identity
from backend.app.reasoning.schemas import (
    CanonicalEvidenceObservation,
    CoordinatedQuestionProposal,
    EngineCandidateScore,
    EngineCoverageReport,
    EngineExecutionOutput,
    EvidenceState,
    ProjectedFeatureRecord,
    QuestionPriorityTier,
    RoutingStatus,
    ScoreType,
)
from ml.probabilistic_expansion.adaptive_questioning import select_next_question_mixed_eig
from ml.probabilistic_expansion.bayesian_model import stable_log_posterior
from ml.probabilistic_expansion.discriminative_model import NativeLightGBMModel, SparseLinearLogitModel
from ml.probabilistic_expansion.uncertainty import compute_single_uncertainty

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()


def _vectorize_ddxplus_full(
    confirmed_obs: list[CanonicalEvidenceObservation],
    vocab_tokens: list[str],
    tok_to_idx: dict[str, int],
) -> tuple[sparse.csr_matrix, int]:
    cols = []
    for obs in confirmed_obs:
        if obs.evidence_state != EvidenceState.PRESENT:
            continue
        src = obs.original_source_concept
        val = obs.anatomical_location or obs.severity or obs.onset or obs.measurement_value
        tok = f"{src}@{val}" if val is not None else src
        if tok in tok_to_idx:
            cols.append(tok_to_idx[tok])
        elif src in tok_to_idx:
            cols.append(tok_to_idx[src])
    uniq = sorted(set(cols))
    row = sparse.csr_matrix((np.ones(len(uniq), dtype=np.float32), (np.zeros(len(uniq), dtype=np.int32), np.array(uniq, dtype=np.int32))), shape=(1, len(vocab_tokens)))
    return row, len(uniq)


def execute_v5c_probabilistic_adapter(
    model_id: str,
    loader: BoundedRuntimeArtifactManager,
    confirmed_obs: list[CanonicalEvidenceObservation],
    proj_records: list[ProjectedFeatureRecord],
    coverage: EngineCoverageReport,
    age: float | None,
    sex: str | None,
    license_profile: str = "unrestricted",
    top_k: int = 10,
) -> dict[str, Any]:
    """Execute a verified V5.0-C saved model strictly honoring training representation, scope & score semantics."""
    t0 = time.perf_counter()
    models_dir = ROOT / "artifacts" / "probabilistic_v5_0_c" / "models"
    reg = json.loads((ROOT / "artifacts" / "probabilistic_v5_0_c" / "registry" / "PROBABILISTIC_MODEL_REGISTRY.json").read_text(encoding="utf-8"))
    entry = next((m for m in reg["models"] if m["model_id"] == model_id), None)
    if not entry:
        raise KeyError(f"Unregistered V5.0-C model_id: {model_id}")

    score_type = (
        ScoreType.SOURCE_SPECIFIC_CLASS_PROBABILITY
        if ("nhamcs" in model_id or "namcs" in model_id)
        else ScoreType.CLOSED_SET_MODEL_PROBABILITY
    )
    pop_scope = str(entry["source_population"])
    eligible_recs = [r for r in proj_records if r.eligible and r.target_feature]

    # Guard NHAMCS / NAMCS missing RFV feature projection -> INELIGIBLE_FEATURES instead of garbage prior!
    if ("nhamcs" in model_id or "namcs" in model_id) and not any(
        str(r.target_feature).startswith(("NAMCS_RFV:", "CLINICAL:PAIN_SCORE")) for r in eligible_recs
    ):
        return {
            "output": EngineExecutionOutput(
                engine_id=model_id,
                engine_version=str(entry["model_version"]),
                eligibility_status=RoutingStatus.INELIGIBLE_FEATURES,
                execution_status="SKIPPED",
                score_type=ScoreType.UNSUPPORTED,
                population_scope=pop_scope,
                class_set_size=int(entry["supported_classes_count"]),
                license_profile=str(entry["license"]),
                coverage=coverage,
                abstained=True,
                abstention_reason="INELIGIBLE_FEATURES_REQUIRES_NAMCS_RFV_CODES",
                limitations=list(entry.get("known_limitations", [])),
                model_evaluation_status=str(entry["independent_evaluation_status"]),
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            ),
            "question_proposal": None,
        }

    # Discriminative LogReg / LightGBM DDXPlus models were trained on complete sparse intake vectors -> guard sparse single-cue queries!
    if model_id in ("ddxplus_logreg_v5c", "ddxplus_lightgbm_v5c"):
        loader._check_fault(model_id)
        sha = entry["artifact_checksums"]["weights_sha256"]
        cls_obj = SparseLinearLogitModel if "logreg" in model_id else NativeLightGBMModel
        mdl = cls_obj.load(models_dir, model_id, verify_sha=sha)
        X1, matched_toks = _vectorize_ddxplus_full(confirmed_obs, mdl.feature_names, {f: i for i, f in enumerate(mdl.feature_names)})
        T = float(entry.get("calibrated_temperature", 1.0))
        probs = mdl.predict_proba(X1, temperature=T)[0]
        unc = compute_single_uncertainty(probs)
        abstained = matched_toks < 2 or unc["max_probability"] < 0.40
        ddx_meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
        cnames = {d["disease_id"]: d["canonical_name"] for d in ddx_meta["diseases"]}
        order = np.argsort(-probs)[: max(1, int(top_k))]
        cands = []
        for idx in order:
            rid = mdl.classes[int(idx)]
            ident = resolve_disease_identity(rid, model_id, cnames.get(rid))
            cands.append(
                EngineCandidateScore(
                    raw_class_id=rid,
                    canonical_disease_id=ident["canonical_disease_id"],
                    display_name=ident["display_name"],
                    disease_type=ident["disease_type"],
                    score_value=round(float(probs[int(idx)]), 6),
                    score_type=score_type,
                    prior_semantics=str(entry["prior_semantics"]),
                    supporting_observations=[r.target_feature for r in eligible_recs[:8] if r.target_feature],
                    limitations=list(entry.get("known_limitations", [])),
                )
            )
        return {
            "output": EngineExecutionOutput(
                engine_id=model_id,
                engine_version=str(entry["model_version"]),
                eligibility_status=RoutingStatus.ELIGIBLE,
                execution_status="ABSTAINED" if abstained else "EXECUTED",
                score_type=score_type,
                population_scope=pop_scope,
                class_set_size=len(mdl.classes),
                license_profile=str(entry["license"]),
                coverage=coverage,
                abstained=bool(abstained),
                abstention_reason="SPARSE_EVIDENCE_LT_2_DISCRIMINATIVE_FEATURES" if matched_toks < 2 else ("LOW_CONFIDENCE" if abstained else None),
                uncertainty=unc,
                candidates=cands,
                explanations=[{"summary": f"{model_id} discriminative full-vector comparison across {len(mdl.classes)} pathologies."}],
                limitations=list(entry.get("known_limitations", [])) + ["Discriminative full-vector training assumes dense intake representation; abstains when <2 tokens present."],
                model_evaluation_status=str(entry["independent_evaluation_status"]),
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            ),
            "question_proposal": None,
        }

    # NHAMCS LogReg / LightGBM
    if model_id in ("nhamcs_ed_logreg_v5c", "nhamcs_ed_lightgbm_v5c"):
        loader._check_fault(model_id)
        sha = entry["artifact_checksums"]["weights_sha256"]
        cls_obj = SparseLinearLogitModel if "logreg" in model_id else NativeLightGBMModel
        mdl = cls_obj.load(models_dir, model_id, verify_sha=sha)
        fmap = {f: i for i, f in enumerate(mdl.feature_names)}
        cols = []
        for r in eligible_recs:
            fn = f"rfv::{r.target_feature}" if f"rfv::{r.target_feature}" in fmap else r.target_feature
            if fn in fmap:
                cols.append(fmap[fn])
        if age is not None:
            ab = int(np.clip(np.searchsorted([5.0, 18.0, 40.0, 65.0], float(age), side="right"), 0, 5))
            if f"age_bin_{ab}" in fmap:
                cols.append(fmap[f"age_bin_{ab}"])
        if sex:
            sf = "sex_m" if str(sex).upper() in ("M", "MALE") else ("sex_f" if str(sex).upper() in ("F", "FEMALE") else "sex_other")
            if sf in fmap:
                cols.append(fmap[sf])
        uniq = sorted(set(cols))
        X1 = sparse.csr_matrix((np.ones(len(uniq), dtype=np.float32), (np.zeros(len(uniq), dtype=np.int32), np.array(uniq, dtype=np.int32))), shape=(1, len(mdl.feature_names)))
        T = float(entry.get("calibrated_temperature", 1.0))
        probs = mdl.predict_proba(X1, temperature=T)[0]
        unc = compute_single_uncertainty(probs)
        from ml.probabilistic_expansion.label_harmonizer import NHAMCS_CODE_DESCRIPTIONS
        order = np.argsort(-probs)[: max(1, int(top_k))]
        cands = []
        for idx in order:
            rid = mdl.classes[int(idx)]
            ident = resolve_disease_identity(rid, model_id, NHAMCS_CODE_DESCRIPTIONS.get(rid))
            cands.append(
                EngineCandidateScore(
                    raw_class_id=rid,
                    canonical_disease_id=ident["canonical_disease_id"],
                    display_name=ident["display_name"],
                    disease_type=ident["disease_type"],
                    score_value=round(float(probs[int(idx)]), 6),
                    score_type=score_type,
                    prior_semantics=str(entry["prior_semantics"]),
                    supporting_observations=[r.target_feature for r in eligible_recs if r.target_feature],
                    limitations=list(entry.get("known_limitations", [])),
                )
            )
        return {
            "output": EngineExecutionOutput(
                engine_id=model_id,
                engine_version=str(entry["model_version"]),
                eligibility_status=RoutingStatus.ELIGIBLE,
                execution_status="EXECUTED",
                score_type=score_type,
                population_scope=pop_scope,
                class_set_size=len(mdl.classes),
                license_profile=str(entry["license"]),
                coverage=coverage,
                abstained=False,
                uncertainty=unc,
                candidates=cands,
                explanations=[{"summary": f"{model_id} ED billing-ICD frequency ranking (unvalidated survey model)."}],
                limitations=list(entry.get("known_limitations", [])),
                model_evaluation_status=str(entry["independent_evaluation_status"]),
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            ),
            "question_proposal": None,
        }

    # Standard ProbabilisticResearchEngine models (ddxplus_mixed_parent_nb_v5c, nhamcs_ed_nb_v5c, namcs_ambulatory_nb_v5c)
    eng = loader.get_probabilistic_engine(model_id)
    ev_by_id = {obs.observation_id: obs for obs in confirmed_obs}
    items = []
    for r in eligible_recs:
        obs = ev_by_id.get(r.observation_id)
        if obs is None:
            continue
        eid_use = obs.original_source_concept if model_id == "ddxplus_mixed_parent_nb_v5c" else r.target_feature
        items.append({
            "evidence_id": eid_use,
            "evidence_state": obs.evidence_state.value,
            "confirmation_status": "CONFIRMED",
            "value_token": str(r.value_conversion) if r.value_conversion is not None else None,
            "temporality": obs.temporality,
            "experiencer": obs.experiencer,
            "license_profile": license_profile,
        })
    resp = eng.predict(items, age=age, sex=sex, top_k=top_k, request_license_profile=license_profile)
    cands = []
    for c in resp.candidates:
        ident = resolve_disease_identity(c.class_id, model_id, c.class_name)
        cands.append(
            EngineCandidateScore(
                raw_class_id=c.class_id,
                canonical_disease_id=ident["canonical_disease_id"],
                display_name=ident["display_name"],
                disease_type=ident["disease_type"],
                score_value=c.probability,
                score_type=score_type,
                prior_semantics=c.prior_semantics.value,
                supporting_observations=[r.target_feature for r in eligible_recs[:10] if r.target_feature],
                limitations=list(c.limitations),
            )
        )

    q_prop = None
    if model_id == "ddxplus_mixed_parent_nb_v5c":
        obs_d = {}
        active_b, absent_b = set(), set()
        for it in items:
            if it["evidence_state"] == "PRESENT":
                k = f"{it['evidence_id']}@{it['value_token']}" if it.get("value_token") else it["evidence_id"]
                obs_d[k] = "PRESENT"
                active_b.add(it["evidence_id"])
            elif it["evidence_state"] == "ABSENT":
                obs_d[it["evidence_id"]] = "ABSENT"
                absent_b.add(it["evidence_id"])
        post = stable_log_posterior(eng.model.predict_log_scores_observed(obs_d, age=age), temperature=eng.temperature)
        nxt = select_next_question_mixed_eig(eng.model, post, set(obs_d.keys()) | active_b | absent_b, active_b, absent_b)
        if nxt:
            ddx_meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
            eq = ddx_meta["evidence_questions"].get(nxt["evidence_id"], {})
            par = eng.model.parent_map.get(nxt["evidence_id"])
            q_prop = CoordinatedQuestionProposal(
                question_id=f"Q_MIXED_{nxt['evidence_id']}",
                canonical_evidence_target=nxt["evidence_id"],
                question_text=str(eq.get("question_en") or nxt["evidence_id"]),
                answer_schema={"data_type": eq.get("data_type", "B"), "possible_values": eq.get("possible_values", [])},
                source_engine=model_id,
                priority_tier=QuestionPriorityTier.BAYESIAN_EIG,
                question_utility_type=ScoreType.QUESTION_INFORMATION_GAIN_BITS,
                utility_value=float(nxt["score"]),
                prerequisites=[par] if par else [],
                license=str(entry["license"]),
                provenance=f"{model_id}::parent_gated_eig",
            )

    return {
        "output": EngineExecutionOutput(
            engine_id=model_id,
            engine_version=str(entry["model_version"]),
            eligibility_status=RoutingStatus.ELIGIBLE,
            execution_status="ABSTAINED" if resp.abstained else "EXECUTED",
            score_type=score_type,
            population_scope=pop_scope,
            class_set_size=int(entry["supported_classes_count"]),
            license_profile=str(entry["license"]),
            coverage=coverage,
            abstained=resp.abstained,
            abstention_reason=resp.abstention_reason,
            uncertainty={"entropy": resp.entropy, "max_probability": resp.max_probability, "margin_top1_top2": resp.margin_top1_top2},
            candidates=cands,
            explanations=[{"summary": f"{model_id} executed under {resp.prior_semantics.value} over {entry['supported_classes_count']} classes."}],
            limitations=list(entry.get("known_limitations", [])),
            model_evaluation_status=str(entry["independent_evaluation_status"]),
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        ),
        "question_proposal": q_prop,
    }
