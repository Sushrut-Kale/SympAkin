"""V5.0-E-R Derived Association Bridge & Retrieval Evaluator Without Mutating Frozen V5.0-B Bundles (Sections 24-26)."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.app.reasoning.association_adapter import execute_association_adapter
from backend.app.reasoning.evidence_dependency_graph import load_ddxplus_crosswalk_lookup
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
from backend.app.reasoning.evidence_projection import _load_canonical_symptom_bridge_candidates, project_ledger_for_engine
from ml.association_reasoning.candidate_index import CohortBundle, load_verified_cohort_bundle
from ml.association_reasoning.reasoning_engine import AssociationReasoningEngine
from ml.preprocessing.ddxplus_builder import build_split_arrays
from ml.preprocessing.leakage_prevention import LockedSplitGuard

ROOT = Path("S:/SympAkin")


def build_derived_bridge_artifact(out_dir: Path | None = None) -> dict[str, Any]:
    """Build derived versioned DDXPlus-to-CohortBundle crosswalk artifact leaving frozen V5.0-B CSR bundles untouched."""
    target_dir = out_dir or (ROOT / "artifacts" / "evaluation_v5_0_e_r" / "association_bridge")
    target_dir.mkdir(parents=True, exist_ok=True)
    cw = load_ddxplus_crosswalk_lookup()
    cand_bridge = _load_canonical_symptom_bridge_candidates()

    bundles = {
        "unrestricted_cohort_1": load_verified_cohort_bundle("unrestricted", 1, verify_checksums=True),
        "unrestricted_cohort_4": load_verified_cohort_bundle("unrestricted", 4, verify_checksums=True),
        "research_only_cohort_1": load_verified_cohort_bundle("research_only", 1, verify_checksums=True),
        "research_only_cohort_4": load_verified_cohort_bundle("research_only", 4, verify_checksums=True),
    }

    bridge_rows: dict[str, Any] = {}
    class_counts: dict[str, int] = {}
    cov_by_bundle = {bk: {"pre_bridge_eids": len(b.ddx_eid_to_symptom_id), "eligible_mapped_eids": 0, "ambiguous_isolated": 0, "partial_isolated": 0} for bk, b in bundles.items()}

    for eid, rec in sorted(cw["by_eid"].items(), key=lambda kv: int(kv[0].split("_")[1]) if "_" in kv[0] else 999):
        bcls = str(rec["bridge_classification"])
        class_counts[bcls] = class_counts.get(bcls, 0) + 1
        cands = list(cand_bridge.get(eid) or [])
        per_bundle: dict[str, str | None] = {}
        is_isolated = bcls in ("AMBIGUOUS", "PARTIAL_MAPPING")
        for bk, bdl in bundles.items():
            if bcls == "AMBIGUOUS":
                cov_by_bundle[bk]["ambiguous_isolated"] += 1
                per_bundle[bk] = None
            elif bcls == "PARTIAL_MAPPING":
                cov_by_bundle[bk]["partial_isolated"] += 1
                per_bundle[bk] = None
            else:
                hit = next((c for c in cands if c in bdl.symptom_to_idx), None)
                per_bundle[bk] = hit
                if hit:
                    cov_by_bundle[bk]["eligible_mapped_eids"] += 1
        bridge_rows[eid] = {
            "ddxplus_evidence_id": eid,
            "bridge_classification": bcls,
            "parent_evidence": rec.get("parent_evidence"),
            "candidate_canonical_ids": cands,
            "isolated_on_secondary_engines": is_isolated,
            "bundle_targets": per_bundle,
        }

    artifact = {
        "bridge_version": "5.0-e-r",
        "frozen_v5_0_b_modified": False,
        "total_ddxplus_definitions": len(bridge_rows),
        "classification_counts": class_counts,
        "coverage_by_bundle": cov_by_bundle,
        "mappings": bridge_rows,
    }
    raw = json.dumps(artifact, indent=2, default=str).encode("utf-8")
    (target_dir / "ddxplus_to_association_bridge_v5er.json").write_bytes(raw)
    artifact["artifact_sha256"] = hashlib.sha256(raw).hexdigest()
    return artifact


def _eval_ranked(
    ranked_ids: list[str],
    true_id: str,
    hits: dict[int, int],
    mrrs: list[float],
    ndcgs: list[float],
) -> None:
    if true_id in ranked_ids:
        pos = ranked_ids.index(true_id) + 1
        for k in hits:
            if pos <= k:
                hits[k] += 1
        mrrs.append(1.0 / pos)
        ndcgs.append(1.0 / float(np.log2(pos + 1.0)))
    else:
        mrrs.append(0.0)
        ndcgs.append(0.0)


def evaluate_association_bridge_paths(n_patients: int = 200) -> dict[str, Any]:
    """Compare pre-bridge CohortBundle vs integrated V5.0-D vs V5.0-E-R bridge across Cohort 1 & 4 on DDXPlus validate."""
    bridge_art = build_derived_bridge_artifact()
    cand_bridge = _load_canonical_symptom_bridge_candidates()
    ddx_bridge_df = pd.read_parquet(ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_49_disease_identity_bridge.parquet")
    ddx_to_c = dict(zip(ddx_bridge_df["v3_disease_id"], ddx_bridge_df["corrected_canonical_id"]))

    meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    vocab = meta["vocab_tokens"]
    guard = LockedSplitGuard(allow_locked_test=False)
    va = build_split_arrays("validate", guard, "validate", meta=meta)
    rng = np.random.default_rng(42)
    sample_idx = rng.choice(len(va["y"]), size=n_patients, replace=False)

    results: dict[str, Any] = {
        "note": "Development comparison strictly on exposed DDXPlus validate split (locked test untouched); heuristic ranking only, not clinical accuracy.",
        "bridge_summary": {
            "total_definitions": bridge_art["total_ddxplus_definitions"],
            "classification_counts": bridge_art["classification_counts"],
            "coverage_by_bundle": bridge_art["coverage_by_bundle"],
        },
        "cohort_evaluations": {},
    }

    for lic, coh in (("unrestricted", 1), ("unrestricted", 4), ("research_only", 1), ("research_only", 4)):
        eng = AssociationReasoningEngine.load_engine(lic, coh)
        bdl = eng.bundle
        eid_key = f"association_{lic}_cohort_{coh}"
        did_set = set(bdl.disease_ids)

        # Track Pre-bridge vs Remediated V5.0-E-R bridge
        pre_abst = 0
        pre_hits10 = 0
        rem_eval_n = 0
        rem_abst = 0
        rem_hits = {1: 0, 5: 0, 10: 0, 20: 0}
        rem_mrrs: list[float] = []
        rem_ndcgs: list[float] = []
        total_obs = 0
        eligible_mapped_obs = 0
        unsupported_obs = 0
        latencies_ms: list[float] = []

        for i in sample_idx:
            true_ddx = meta["diseases"][int(va["y"][i])]["disease_id"]
            canon_t = ddx_to_c.get(true_ddx)
            if not canon_t or canon_t not in did_set:
                continue
            rem_eval_n += 1
            cols = va["X"][i].indices
            obs_dict: dict[str, dict[str, Any]] = {}
            for ci in cols:
                b_tok = vocab[int(ci)].split("@", 1)[0]
                v_tok = vocab[int(ci)].split("@", 1)[1] if "@" in vocab[int(ci)] else None
                obs_dict[b_tok] = {"presence_status": "PRESENT", "value": v_tok}

            # Path 1: Pre-bridge direct bundle path
            pre_sids = list(dict.fromkeys([bdl.ddx_eid_to_symptom_id[e] for e in obs_dict if e in bdl.ddx_eid_to_symptom_id]))
            if not pre_sids:
                pre_abst += 1
            else:
                r_pre = eng.rank_candidates([{"canonical_evidence_id": s, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"} for s in pre_sids], top_k=10, include_questions=False)
                if canon_t in [c.canonical_disease_id for c in r_pre.candidates]:
                    pre_hits10 += 1

            # Path 2: Remediated V5.0-E-R crosswalk projection (preserving parent-child, license, and isolating ambiguous/partial)
            t0 = time.perf_counter()
            pl = {"age": float(va["age"][i]), "sex": "M" if va["sex_m"][i] == 1 else "F", "observed_answers": obs_dict, "pending_proposals": [], "proposal_audit_log": [], "license_profile": lic}
            led = build_ledger_from_session_payload(f"br_{coh}_{i}", pl, revision=1, include_pending=False)
            proj = project_ledger_for_engine(led, eid_key, target_license=lic)
            total_obs += proj["coverage"].confirmed_observation_count

            confirmed = ledger_confirmed_only(led)
            obs_map = {o.observation_id: o for o in confirmed}
            ev_list: list[dict[str, Any]] = []
            seen_c: set[str] = set()
            for r in proj["records"]:
                if not r.eligible or not r.target_feature:
                    continue
                obs = obs_map[r.observation_id]
                csid = r.target_feature
                if csid not in bdl.symptom_to_idx:
                    alts = cand_bridge.get(obs.original_source_concept) or []
                    csid = next((c for c in alts if c in bdl.symptom_to_idx), "")
                if csid and csid not in seen_c:
                    seen_c.add(csid)
                    ev_list.append({"canonical_evidence_id": csid, "evidence_state": obs.evidence_state.value, "confirmation_status": "CONFIRMED"})

            eligible_mapped_obs += len(ev_list)
            unsupported_obs += max(0, len(obs_dict) - len(ev_list))
            if not ev_list:
                rem_abst += 1
                rem_mrrs.append(0.0)
                rem_ndcgs.append(0.0)
            else:
                r_rem = eng.rank_candidates(ev_list, top_k=20, include_questions=False)
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                if r_rem.abstained:
                    rem_abst += 1
                ranked_ids = [c.canonical_disease_id for c in r_rem.candidates]
                _eval_ranked(ranked_ids, canon_t, rem_hits, rem_mrrs, rem_ndcgs)

        results["cohort_evaluations"][eid_key] = {
            "n_target_matched_patients": rem_eval_n,
            "indexed_diseases": len(bdl.disease_ids),
            "pre_bridge_path": {
                "abstention_rate": round(pre_abst / max(1, rem_eval_n), 4),
                "recall_at_10": round(pre_hits10 / max(1, rem_eval_n), 4),
            },
            "remediated_v5_0_e_r_path": {
                "total_patient_observations": total_obs,
                "eligible_mapped_observations": eligible_mapped_obs,
                "unsupported_or_filtered_observations": unsupported_obs,
                "patient_observation_coverage_rate": round(eligible_mapped_obs / max(1, total_obs), 4),
                "candidate_retrieval_rate": round((rem_eval_n - rem_abst) / max(1, rem_eval_n), 4),
                "abstention_rate": round(rem_abst / max(1, rem_eval_n), 4),
                "recall_at_1": round(rem_hits[1] / max(1, rem_eval_n), 4),
                "recall_at_5": round(rem_hits[5] / max(1, rem_eval_n), 4),
                "recall_at_10": round(rem_hits[10] / max(1, rem_eval_n), 4),
                "recall_at_20": round(rem_hits[20] / max(1, rem_eval_n), 4),
                "mrr": round(float(np.mean(rem_mrrs)) if rem_mrrs else 0.0, 4),
                "ndcg_at_20": round(float(np.mean(rem_ndcgs)) if rem_ndcgs else 0.0, 4),
                "mean_latency_ms": round(float(np.mean(latencies_ms)) if latencies_ms else 0.0, 2),
            },
        }
    return results
