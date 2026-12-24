"""Comprehensive SYMPAKIN V3.1 Independent Audit, Parity, Concurrency, Offline & Reproducibility Suite."""

from __future__ import annotations

import ast
import csv
import hashlib
import importlib.metadata
import json
import os
import re
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

ROOT = Path(r"S:\SympAkin")
sys.path.insert(0, str(ROOT))

from backend.app.config.settings import Settings  # noqa: E402
from backend.app.inference.math_engine import (  # noqa: E402
    EPS,
    apply_temperature_scaling_log_probs,
    binary_evidence_log_likelihood,
    expected_information_gain_binary_batch,
    expected_information_gain_multivalue,
    shannon_entropy_bits,
)
from backend.app.main import create_app  # noqa: E402
from backend.app.questioning.eig_policy import (  # noqa: E402
    evaluate_stopping_criteria,
    filter_eligible_evidences,
    select_next_question_eig,
)
from ml.model_registry.registry import load_verified_bayesian_artifact  # noqa: E402
from ml.preprocessing.ddxplus_builder import build_split_arrays  # noqa: E402
from ml.preprocessing.leakage_prevention import (  # noqa: E402
    FORBIDDEN_TARGET_COLUMNS,
    LockedSplitGuard,
    PatientSimulatorView,
)


DOC_V31 = ROOT / "documentation" / "v3_1"
DOC_V31.mkdir(parents=True, exist_ok=True)
DATA_REPO = ROOT / "medical_data_repository"


def sha256_file(path: Path, chunk_size: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def wilson_ci_95(k: int, n: int) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (round(float(max(0.0, center - half)), 6), round(float(min(1.0, center + half)), 6))


def ece_score(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 15) -> float:
    conf = np.max(probs, axis=1)
    pred = np.argmax(probs, axis=1)
    acc = (pred == y_true).astype(np.float64)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for b in range(n_bins):
        lo, hi = edges[b], edges[b + 1]
        mask = (conf >= lo) & (conf <= hi if b == n_bins - 1 else conf < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(acc[mask])) - float(np.mean(conf[mask])))
    return float(ece)


def brier_and_nll(probs: np.ndarray, y_true: np.ndarray) -> tuple[float, float]:
    n, k = probs.shape
    one_hot = np.zeros((n, k), dtype=np.float64)
    one_hot[np.arange(n), y_true] = 1.0
    brier = float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))
    p_true = np.clip(probs[np.arange(n), y_true], 1e-15, 1.0)
    nll = float(-np.mean(np.log(p_true)))
    return brier, nll


def verify_manifest_and_repo() -> dict[str, Any]:
    manifest_p = ROOT / "artifacts" / "snapshot_v2_frozen" / "DATASET_VERSION_MANIFEST.json"
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    files = manifest["checksum_verified_files"]
    missing = []
    size_or_row_mismatches = []
    sha_mismatches = []
    verified_sha = 0
    for entry in files:
        fp = ROOT / entry["path"]
        if not fp.is_file():
            missing.append(entry["path"])
            continue
        if fp.stat().st_size != entry["size_bytes"]:
            size_or_row_mismatches.append({"path": entry["path"], "kind": "size"})
        if fp.suffix == ".parquet":
            meta = pq.read_metadata(fp)
            if int(meta.num_rows) != int(entry["num_rows"]):
                size_or_row_mismatches.append({"path": entry["path"], "kind": "rows"})
        actual_sha = sha256_file(fp)
        if actual_sha != entry["sha256"]:
            sha_mismatches.append(entry["path"])
        else:
            verified_sha += 1

    # Verify core parquet row counts directly
    core_dir = DATA_REPO / "05_integrated" / "research_ready_core"
    core_counts = {}
    for p in sorted(core_dir.glob("*.parquet")):
        core_counts[p.name] = int(pq.read_metadata(p).num_rows)

    q_bank = pq.read_metadata(DATA_REPO / "05_integrated" / "adaptive_questioning_research" / "patient_facing_questions_all_research.parquet")
    elig = pq.read_metadata(core_dir / "disease_research_eligibility.parquet")
    quarantine_files = sorted(str(p.relative_to(DATA_REPO)).replace("\\", "/") for p in (DATA_REPO / "05_integrated" / "unverified_quarantine").glob("*.parquet"))
    restricted_files = sorted(str(p.relative_to(DATA_REPO)).replace("\\", "/") for p in (DATA_REPO / "05_integrated" / "restricted").rglob("*") if p.is_file())

    return {
        "manifest_total_files": len(files),
        "missing_files": missing,
        "size_or_row_mismatches": size_or_row_mismatches,
        "sha256_verified_count": verified_sha,
        "sha256_mismatches": sha_mismatches,
        "core_parquet_row_counts": core_counts,
        "research_ready_core_sum": sum(core_counts.values()),
        "patient_facing_questions_rows": int(q_bank.num_rows),
        "disease_eligibility_rows": int(elig.num_rows),
        "quarantine_parquet_files": quarantine_files,
        "restricted_files_count": len(restricted_files),
    }


def verify_patient_id_overlaps(meta: dict[str, Any]) -> dict[str, Any]:
    guard = LockedSplitGuard(allow_locked_test=True)
    tr = build_split_arrays("train_fit", guard, "audit_only", meta=meta)
    ca = build_split_arrays("calibration", guard, "audit_only", meta=meta)
    va = build_split_arrays("validate", guard, "audit_only", meta=meta)
    te = build_split_arrays("test", guard, "audit_only", meta=meta)

    s_tr = set(map(str, tr["patient_ids"]))
    s_ca = set(map(str, ca["patient_ids"]))
    s_va = set(map(str, va["patient_ids"]))
    s_te = set(map(str, te["patient_ids"]))

    return {
        "counts": {
            "train_fit": int(len(tr["patient_ids"])),
            "calibration": int(len(ca["patient_ids"])),
            "validate": int(len(va["patient_ids"])),
            "test": int(len(te["patient_ids"])),
        },
        "unique_ids": {
            "train_fit": len(s_tr),
            "calibration": len(s_ca),
            "validate": len(s_va),
            "test": len(s_te),
        },
        "overlaps": {
            "train_fit_vs_calibration": len(s_tr & s_ca),
            "train_fit_vs_validate": len(s_tr & s_va),
            "train_fit_vs_test": len(s_tr & s_te),
            "calibration_vs_validate": len(s_ca & s_va),
            "calibration_vs_test": len(s_ca & s_te),
            "validate_vs_test": len(s_va & s_te),
        },
    }


def build_sim_from_row(va: dict[str, Any], meta: dict[str, Any], idx: int) -> PatientSimulatorView:
    vocab = meta["vocab_tokens"]
    base_evs = meta["base_evidences"]
    row_x = va["X"][idx].toarray().ravel()
    hidden: dict[str, Any] = {}
    for ci in row_x.nonzero()[0]:
        tok = vocab[int(ci)]
        if "@" in tok:
            be, val = tok.split("@", 1)
            hidden[be] = val
        else:
            hidden[tok] = True
    init_eid = base_evs[int(va["init_ev_idx"][idx])]
    return PatientSimulatorView(
        patient_id=str(va["patient_ids"][idx]),
        age=float(va["age"][idx]),
        sex="M" if va["sex_m"][idx] == 1 else "F",
        initial_evidence=init_eid,
        hidden_evidences=hidden,
        hidden_diagnosis=meta["diseases"][int(va["y"][idx])]["disease_id"],
    )


def evaluate_validate_calibration_and_adaptive(meta: dict[str, Any]) -> dict[str, Any]:
    """Evaluate strictly on PERMITTED validate partition (never touching locked test)."""
    model_dir = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3"
    arrays, manifest = load_verified_bayesian_artifact(model_dir)
    T = float(manifest.get("calibration_temperature") or arrays.get("temperature", np.array([1.0]))[0])

    va = build_split_arrays("validate", LockedSplitGuard(allow_locked_test=False), "validate", meta=meta)
    diseases = [d["disease_id"] for d in meta["diseases"]]
    d_to_idx = {d: i for i, d in enumerate(diseases)}
    vocab = meta["vocab_tokens"]
    tok_to_idx = {t: i for i, t in enumerate(vocab)}
    base_evs = meta["base_evidences"]
    base_to_idx = {e: i for i, e in enumerate(base_evs)}
    ev_q = meta["evidence_questions"]

    log_prior = arrays["log_prior"]
    p_tok = arrays["p_tok_given_d"]
    p_base = arrays["p_base_given_d"]
    p_sex = arrays["p_sex_m_given_d"]
    p_age = arrays["p_age_b_given_d"]
    age_edges = arrays["age_edges"]

    # Deterministic stride-selected sample of 2000 validate cases
    sample_idx = np.linspace(0, len(va["y"]) - 1, num=2000, dtype=int)
    rng = np.random.default_rng(42)

    budgets = [5, 10, 20]
    adaptive_summary: dict[str, Any] = {}
    mv_cand_count = 0
    mv_abs_diffs: list[float] = []

    for budget in budgets:
        probs_list = []
        y_list = []
        q_counts = []
        abstain_count = 0
        mrr_sum = 0.0

        for idx in sample_idx:
            sim = build_sim_from_row(va, meta, int(idx))
            st = sim.initial_disclosed_state()
            lp = log_prior.copy()
            if st.sex == "M":
                lp += np.log(np.clip(p_sex, EPS, 1.0 - EPS))
            elif st.sex == "F":
                lp += np.log(np.clip(1.0 - p_sex, EPS, 1.0 - EPS))
            ab = int(np.searchsorted(age_edges[1:-1], float(st.age), side="right"))
            lp += np.log(np.clip(p_age[ab, :], EPS, 1.0 - EPS))

            observed = dict(st.observed_answers)
            for eid, val in observed.items():
                bi = base_to_idx.get(eid)
                if bi is not None:
                    lp += binary_evidence_log_likelihood(p_base[bi, :], "PRESENT")

            asked = 0
            abstained = False
            while asked < budget:
                probs = apply_temperature_scaling_log_probs(lp, T)
                elig = filter_eligible_evidences(base_evs, ev_q, observed, st.age, st.sex)
                cand = select_next_question_eig(probs, elig, base_to_idx, p_base, ev_q)
                dec = evaluate_stopping_criteria(probs, asked, budget, cand.expected_information_gain if cand else None)
                if dec.should_stop or cand is None:
                    abstained = dec.abstain
                    break

                # Measure binary vs multivalue EIG discrepancy on C/M candidates at budget=20
                if budget == 20 and cand.data_type in ("C", "M") and len(mv_abs_diffs) < 200:
                    mv_cand_count += 1
                    poss = ev_q.get(cand.evidence_id, {}).get("possible_values") or []
                    val_vecs = [p_tok[tok_to_idx[f"{cand.evidence_id}@{pv}"], :] for pv in poss if f"{cand.evidence_id}@{pv}" in tok_to_idx]
                    if len(val_vecs) >= 2:
                        bi = base_to_idx[cand.evidence_id]
                        sum_p = np.clip(np.sum(val_vecs, axis=0), 0.0, 1.0)
                        p_absent = np.clip(1.0 - sum_p, 1e-12, 1.0)
                        mv_eig = expected_information_gain_multivalue(probs, val_vecs + [p_absent])
                        mv_abs_diffs.append(abs(float(mv_eig) - float(cand.expected_information_gain)))

                ans = sim.answer_question(cand.evidence_id, default_binary=False)
                if isinstance(ans, str):
                    observed[cand.evidence_id] = ans
                    tok = f"{cand.evidence_id}@{ans}"
                    if tok in tok_to_idx:
                        lp += np.log(np.clip(p_tok[tok_to_idx[tok], :], EPS, 1.0 - EPS))
                    elif cand.evidence_id in base_to_idx:
                        lp += binary_evidence_log_likelihood(p_base[base_to_idx[cand.evidence_id], :], "PRESENT")
                elif ans is True:
                    observed[cand.evidence_id] = True
                    lp += binary_evidence_log_likelihood(p_base[base_to_idx[cand.evidence_id], :], "PRESENT")
                else:
                    observed[cand.evidence_id] = False
                    lp += binary_evidence_log_likelihood(p_base[base_to_idx[cand.evidence_id], :], "ABSENT")
                asked += 1

            final_probs = apply_temperature_scaling_log_probs(lp, T)
            if asked >= budget:
                dec_end = evaluate_stopping_criteria(final_probs, asked, budget, None)
                abstained = dec_end.abstain
            y_true = int(va["y"][idx])
            order = np.argsort(-final_probs)
            rank = int(np.where(order == y_true)[0][0]) + 1
            mrr_sum += 1.0 / rank
            probs_list.append(final_probs)
            y_list.append(y_true)
            q_counts.append(asked)
            if abstained:
                abstain_count += 1

        p_mat = np.vstack(probs_list)
        y_arr = np.asarray(y_list, dtype=int)
        top1_hits = (np.argmax(p_mat, axis=1) == y_arr)
        top3_idx = np.argsort(-p_mat, axis=1)[:, :3]
        top3_hits = np.any(top3_idx == y_arr[:, None], axis=1)
        brier, nll = brier_and_nll(p_mat, y_arr)
        ece = ece_score(p_mat, y_arr, n_bins=15)

        # Macro F1 across observed classes
        f1s = []
        for c in range(len(diseases)):
            tp = int(np.sum((np.argmax(p_mat, axis=1) == c) & (y_arr == c)))
            fp = int(np.sum((np.argmax(p_mat, axis=1) == c) & (y_arr != c)))
            fn = int(np.sum((np.argmax(p_mat, axis=1) != c) & (y_arr == c)))
            denom = 2 * tp + fp + fn
            if denom > 0:
                f1s.append((2.0 * tp) / denom)

        k1 = int(np.sum(top1_hits))
        n_eval = len(y_arr)
        adaptive_summary[f"B_{budget}"] = {
            "n_cases": n_eval,
            "top1_accuracy_all": round(float(k1 / n_eval), 6),
            "top1_ci95": wilson_ci_95(k1, n_eval),
            "top3_accuracy_all": round(float(np.mean(top3_hits)), 6),
            "macro_f1": round(float(np.mean(f1s)), 6),
            "mrr": round(float(mrr_sum / n_eval), 6),
            "brier_score": round(brier, 6),
            "nll": round(nll, 6),
            "ece_15bins": round(ece, 6),
            "mean_questions": round(float(np.mean(q_counts)), 4),
            "median_questions": round(float(np.median(q_counts)), 4),
            "abstain_count": abstain_count,
            "abstention_rate": round(float(abstain_count / n_eval), 6),
        }

    # Check locked_test_results.json and phase14_benchmark_results.json read-only (never re-evaluate test)
    locked_json = json.loads((ROOT / "benchmarks" / "results" / "locked_test_results.json").read_text(encoding="utf-8"))
    baseline_json = json.loads((ROOT / "benchmarks" / "results" / "phase14_benchmark_results.json").read_text(encoding="utf-8"))

    return {
        "validate_adaptive_by_budget": adaptive_summary,
        "multivalue_vs_binary_eig_probe": {
            "c_or_m_candidates_sampled": len(mv_abs_diffs),
            "mean_abs_diff_bits": round(float(np.mean(mv_abs_diffs)), 6) if mv_abs_diffs else 0.0,
            "max_abs_diff_bits": round(float(np.max(mv_abs_diffs)), 6) if mv_abs_diffs else 0.0,
        },
        "v3_0_preserved_locked_test": locked_json,
        "v3_0_preserved_baselines": baseline_json,
    }


def verify_api_vs_offline_parity(meta: dict[str, Any]) -> dict[str, Any]:
    model_dir = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3"
    arrays, manifest = load_verified_bayesian_artifact(model_dir)
    T = float(manifest.get("calibration_temperature") or arrays.get("temperature", np.array([1.0]))[0])

    va = build_split_arrays("validate", LockedSplitGuard(allow_locked_test=False), "validate", meta=meta)
    vocab = meta["vocab_tokens"]
    tok_to_idx = {t: i for i, t in enumerate(vocab)}
    base_evs = meta["base_evidences"]
    base_to_idx = {e: i for i, e in enumerate(base_evs)}
    ev_q = meta["evidence_questions"]

    log_prior = arrays["log_prior"]
    p_tok = arrays["p_tok_given_d"]
    p_base = arrays["p_base_given_d"]
    p_sex = arrays["p_sex_m_given_d"]
    p_age = arrays["p_age_b_given_d"]
    age_edges = arrays["age_edges"]

    max_prob_diff = 0.0
    exact_q_matches = 0
    exact_top1_matches = 0
    n_cases = 20

    with tempfile.TemporaryDirectory() as td:
        settings = Settings(
            env="test",
            dataset_snapshot_version="V2_FROZEN_2026_12_24",
            model_dir=model_dir,
            session_db_path=Path(td) / "parity.db",
            session_ttl_seconds=3600,
            default_max_questions=5,
            min_eig_threshold=0.015,
            entropy_abstention_threshold=2.8,
            confidence_abstention_threshold=0.25,
            max_body_bytes=65536,
            rate_limit_per_minute=2000,
            allowed_origins=("http://127.0.0.1:3000",),
            admin_key="parity-admin",
        )
        app = create_app(settings_override=settings)
        with TestClient(app) as client:
            for idx in range(n_cases):
                sim = build_sim_from_row(va, meta, idx * 500)
                st_init = sim.initial_disclosed_state()

                # Offline loop
                lp = log_prior.copy()
                if st_init.sex == "M":
                    lp += np.log(np.clip(p_sex, EPS, 1.0 - EPS))
                elif st_init.sex == "F":
                    lp += np.log(np.clip(1.0 - p_sex, EPS, 1.0 - EPS))
                ab = int(np.searchsorted(age_edges[1:-1], float(st_init.age), side="right"))
                lp += np.log(np.clip(p_age[ab, :], EPS, 1.0 - EPS))
                init_eid = st_init.initial_evidence
                lp += binary_evidence_log_likelihood(p_base[base_to_idx[init_eid], :], "PRESENT")
                obs_off = {init_eid: True}

                # API start with exact evidence_id chief complaint so start state matches 1:1
                api_st = client.post(
                    "/api/v1/assessment/start",
                    json={"age": st_init.age, "sex": st_init.sex, "chief_complaint": init_eid, "max_questions": 5, "include_kg_context": False},
                ).json()
                sid, tok = api_st["session_id"], api_st["session_token"]
                hdrs = {"X-Session-Token": tok}

                q_match_all = True
                api_q = api_st["next_question"]
                off_q_list: list[str] = []
                api_q_list: list[str] = []

                for _ in range(5):
                    probs_off = apply_temperature_scaling_log_probs(lp, T)
                    elig = filter_eligible_evidences(base_evs, ev_q, obs_off, st_init.age, st_init.sex)
                    cand_off = select_next_question_eig(probs_off, elig, base_to_idx, p_base, ev_q)
                    dec_off = evaluate_stopping_criteria(probs_off, len(off_q_list), 5, cand_off.expected_information_gain if cand_off else None)
                    if dec_off.should_stop or cand_off is None:
                        if api_q is not None:
                            q_match_all = False
                        break
                    if api_q is None or api_q["evidence_id"] != cand_off.evidence_id:
                        q_match_all = False
                        break
                    off_q_list.append(cand_off.evidence_id)
                    api_q_list.append(api_q["evidence_id"])

                    ans = sim.answer_question(cand_off.evidence_id, default_binary=False)
                    pst = "PRESENT" if (ans is True or isinstance(ans, str)) else "ABSENT"
                    val = ans if isinstance(ans, str) else None

                    # Offline update
                    obs_off[cand_off.evidence_id] = ans
                    if pst == "PRESENT" and val is not None and f"{cand_off.evidence_id}@{val}" in tok_to_idx:
                        lp += np.log(np.clip(p_tok[tok_to_idx[f"{cand_off.evidence_id}@{val}"], :], EPS, 1.0 - EPS))
                    else:
                        lp += binary_evidence_log_likelihood(p_base[base_to_idx[cand_off.evidence_id], :], pst)

                    # API update
                    r_ans = client.post(
                        f"/api/v1/assessment/{sid}/answer",
                        headers=hdrs,
                        json={"evidence_id": cand_off.evidence_id, "presence_status": pst, "value": val},
                    ).json()
                    api_q = r_ans["next_question"]
                    if r_ans["state"] != "QUESTION_PENDING":
                        break

                probs_off = apply_temperature_scaling_log_probs(lp, T)
                api_diff = client.get(f"/api/v1/assessment/{sid}/differential?top_k=1", headers=hdrs).json()
                top1_off_id = meta["diseases"][int(np.argmax(probs_off))]["disease_id"]
                top1_off_p = float(np.max(probs_off))
                top1_api_id = api_diff["candidates"][0]["disease_id"]
                top1_api_p = float(api_diff["candidates"][0]["calibrated_benchmark_score"])
                max_prob_diff = max(max_prob_diff, abs(top1_off_p - top1_api_p))
                if q_match_all:
                    exact_q_matches += 1
                if top1_off_id == top1_api_id:
                    exact_top1_matches += 1

    return {
        "n_cases_tested": n_cases,
        "exact_question_sequence_matches": exact_q_matches,
        "exact_top1_matches": exact_top1_matches,
        "max_top1_probability_abs_diff": round(max_prob_diff, 8),
    }


def benchmark_concurrent_workflows() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        t0 = time.perf_counter()
        settings = Settings(
            env="test",
            dataset_snapshot_version="V2_FROZEN_2026_12_24",
            model_dir=ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3",
            session_db_path=Path(td) / "bench_concurrent.db",
            session_ttl_seconds=3600,
            default_max_questions=5,
            min_eig_threshold=0.015,
            entropy_abstention_threshold=2.8,
            confidence_abstention_threshold=0.25,
            max_body_bytes=65536,
            rate_limit_per_minute=10000,
            allowed_origins=("http://127.0.0.1:3000",),
            admin_key="bench-admin",
        )
        app = create_app(settings_override=settings)
        with TestClient(app) as client:
            startup_ms = (time.perf_counter() - t0) * 1000.0
            proc = psutil.Process(os.getpid())
            rss_before_mb = proc.memory_info().rss / (1024 * 1024)

            latencies: dict[str, list[float]] = {
                "start": [], "answer": [], "differential": [], "explanation": [], "finish": []
            }
            all_lats: list[float] = []
            errors = 0

            def run_session(worker_i: int) -> list[tuple[str, float, int]]:
                recs: list[tuple[str, float, int]] = []
                s_t0 = time.perf_counter()
                r0 = client.post(
                    "/api/v1/assessment/start",
                    json={"age": 30 + (worker_i % 40), "sex": "M" if worker_i % 2 == 0 else "F", "chief_complaint": "fever", "max_questions": 5, "include_kg_context": True},
                )
                recs.append(("start", (time.perf_counter() - s_t0) * 1000.0, r0.status_code))
                if r0.status_code != 200:
                    return recs
                data = r0.json()
                sid, tok = data["session_id"], data["session_token"]
                hdrs = {"X-Session-Token": tok}
                nq = data["next_question"]
                for step in range(5):
                    if not nq:
                        break
                    a_t0 = time.perf_counter()
                    ra = client.post(
                        f"/api/v1/assessment/{sid}/answer",
                        headers=hdrs,
                        json={"evidence_id": nq["evidence_id"], "presence_status": "ABSENT" if step % 2 else "PRESENT"},
                    )
                    recs.append(("answer", (time.perf_counter() - a_t0) * 1000.0, ra.status_code))
                    if ra.status_code != 200:
                        break
                    nq = ra.json().get("next_question")
                    if ra.json()["state"] != "QUESTION_PENDING":
                        break

                d_t0 = time.perf_counter()
                rd = client.get(f"/api/v1/assessment/{sid}/differential", headers=hdrs)
                recs.append(("differential", (time.perf_counter() - d_t0) * 1000.0, rd.status_code))

                e_t0 = time.perf_counter()
                re_ = client.get(f"/api/v1/assessment/{sid}/explanation", headers=hdrs)
                recs.append(("explanation", (time.perf_counter() - e_t0) * 1000.0, re_.status_code))

                f_t0 = time.perf_counter()
                rf = client.post(f"/api/v1/assessment/{sid}/finish", headers=hdrs)
                recs.append(("finish", (time.perf_counter() - f_t0) * 1000.0, rf.status_code))
                return recs

            wall_t0 = time.perf_counter()
            with ThreadPoolExecutor(max_workers=8) as ex:
                results = list(ex.map(run_session, range(20)))
            wall_s = time.perf_counter() - wall_t0

            for sess_recs in results:
                for ep, dt_ms, sc in sess_recs:
                    latencies[ep].append(dt_ms)
                    all_lats.append(dt_ms)
                    if sc != 200:
                        errors += 1

            integrity_ok = app.state.assessment_service.sessions.check_integrity()
            rss_after_mb = proc.memory_info().rss / (1024 * 1024)

    def pct(arr: list[float], q: float) -> float:
        return round(float(np.percentile(arr, q)), 3) if arr else 0.0

    per_ep = {
        ep: {
            "count": len(vals),
            "p50_ms": pct(vals, 50),
            "p95_ms": pct(vals, 95),
            "p99_ms": pct(vals, 99),
        }
        for ep, vals in latencies.items()
    }
    return {
        "concurrent_sessions": 20,
        "thread_pool_workers": 8,
        "total_requests": len(all_lats),
        "unexpected_non_200_count": errors,
        "cold_startup_ms": round(startup_ms, 2),
        "wall_seconds": round(wall_s, 3),
        "throughput_rps": round(len(all_lats) / wall_s, 2) if wall_s > 0 else 0.0,
        "overall_p50_ms": pct(all_lats, 50),
        "overall_p95_ms": pct(all_lats, 95),
        "overall_p99_ms": pct(all_lats, 99),
        "per_endpoint_latency": per_ep,
        "rss_before_mb": round(rss_before_mb, 2),
        "rss_after_mb": round(rss_after_mb, 2),
        "sqlite_integrity_ok_post_concurrency": integrity_ok,
    }


def verify_offline_socket_isolation() -> dict[str, Any]:
    blocked_attempts: list[str] = []
    orig_connect = socket.socket.connect
    orig_create_conn = socket.create_connection

    def _is_loopback(addr: Any) -> bool:
        host = addr[0] if isinstance(addr, (tuple, list)) and addr else str(addr)
        return host in ("127.0.0.1", "localhost", "::1", "", None)

    def guarded_connect(self_sock, address):
        if not _is_loopback(address):
            blocked_attempts.append(f"connect:{address}")
            raise OSError(f"OFFLINE_GUARD blocked outbound socket connect to {address}")
        return orig_connect(self_sock, address)

    def guarded_create_connection(address, *args, **kwargs):
        if not _is_loopback(address):
            blocked_attempts.append(f"create_connection:{address}")
            raise OSError(f"OFFLINE_GUARD blocked outbound socket create_connection to {address}")
        return orig_create_conn(address, *args, **kwargs)

    socket.socket.connect = guarded_connect  # type: ignore[assignment]
    socket.create_connection = guarded_create_connection  # type: ignore[assignment]
    try:
        with tempfile.TemporaryDirectory() as td:
            settings = Settings(
                env="offline-test",
                dataset_snapshot_version="V2_FROZEN_2026_12_24",
                model_dir=ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3",
                session_db_path=Path(td) / "offline.db",
                session_ttl_seconds=3600,
                default_max_questions=5,
                min_eig_threshold=0.015,
                entropy_abstention_threshold=2.8,
                confidence_abstention_threshold=0.25,
                max_body_bytes=65536,
                rate_limit_per_minute=120,
                allowed_origins=("http://127.0.0.1:3000",),
                admin_key="offline-admin",
            )
            app = create_app(settings_override=settings)
            with TestClient(app) as client:
                r0 = client.post("/api/v1/assessment/start", json={"age": 45, "sex": "F", "chief_complaint": "cough", "include_kg_context": True})
                assert r0.status_code == 200
                s0 = r0.json()
                hdrs = {"X-Session-Token": s0["session_token"]}
                nq = s0["next_question"]
                r1 = client.post(f"/api/v1/assessment/{s0['session_id']}/answer", headers=hdrs, json={"evidence_id": nq["evidence_id"], "presence_status": "PRESENT"})
                assert r1.status_code == 200
                rd = client.get(f"/api/v1/assessment/{s0['session_id']}/differential", headers=hdrs)
                assert rd.status_code == 200
                re_ = client.get(f"/api/v1/assessment/{s0['session_id']}/explanation", headers=hdrs)
                assert re_.status_code == 200
                rf = client.post(f"/api/v1/assessment/{s0['session_id']}/finish", headers=hdrs)
                assert rf.status_code == 200
    finally:
        socket.socket.connect = orig_connect  # type: ignore[assignment]
        socket.create_connection = orig_create_conn  # type: ignore[assignment]

    return {
        "outbound_network_blocked": True,
        "blocked_outbound_attempts_count": len(blocked_attempts),
        "blocked_outbound_attempts": blocked_attempts,
        "offline_full_workflow_passed": len(blocked_attempts) == 0,
    }


def scan_dependencies_and_urls() -> dict[str, Any]:
    imported_top: set[str] = set()
    external_urls: list[dict[str, Any]] = []
    forbidden_ai_sdks = {"openai", "anthropic", "google.generativeai", "google.genai", "boto3", "cohere", "mistralai"}
    found_ai_sdks: list[str] = []

    stdlib = set(sys.stdlib_module_names)
    local_roots = {"backend", "ml", "scripts", "tests"}

    for base in (ROOT / "backend", ROOT / "ml"):
        for py in sorted(base.rglob("*.py")):
            src = py.read_text(encoding="utf-8", errors="ignore")
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for n in node.names:
                        top = n.name.split(".")[0]
                        if n.name in forbidden_ai_sdks or top in forbidden_ai_sdks:
                            found_ai_sdks.append(f"{py.relative_to(ROOT)}:{n.name}")
                        if top not in stdlib and top not in local_roots:
                            imported_top.add(top)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    if node.module in forbidden_ai_sdks or top in forbidden_ai_sdks:
                        found_ai_sdks.append(f"{py.relative_to(ROOT)}:{node.module}")
                    if top not in stdlib and top not in local_roots:
                        imported_top.add(top)
            for m in re.finditer(r"https?://[^\s'\"<>]+", src):
                external_urls.append({"file": str(py.relative_to(ROOT)).replace("\\", "/"), "url": m.group(0)})

    # Generate exact pinned lockfile from current .venv
    freeze_proc = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True)
    (ROOT / "requirements_v3_1.lock.txt").write_text(freeze_proc.stdout, encoding="utf-8")

    return {
        "imported_third_party_modules": sorted(imported_top),
        "forbidden_cloud_ai_sdks_found": found_ai_sdks,
        "urls_in_backend_and_ml_count": len(external_urls),
        "urls_in_backend_and_ml": external_urls,
        "lockfile_package_count": len([ln for ln in freeze_proc.stdout.splitlines() if ln.strip()]),
    }


def write_feature_availability_matrix(meta: dict[str, Any]) -> int:
    out_csv = DOC_V31 / "FEATURE_AVAILABILITY_MATRIX.csv"
    rows: list[list[str]] = []
    # 1. Core runtime features
    rows.append(["age", "DEMOGRAPHICS", "YES", "train_fit (923032)", "NONE", "Validated Float in [0, 120] via StartAssessmentRequest"])
    rows.append(["sex", "DEMOGRAPHICS", "YES", "train_fit (923032)", "NONE", "Validated Literal['M','F','UNKNOWN']"])
    rows.append(["initial_complaint", "DISCLOSED_EVIDENCE", "YES", "train_fit + metadata", "NONE", "Mapped via TerminologyResolver only; never reveals hidden label"])

    # 2. DDXPlus base evidences
    ev_q = meta["evidence_questions"]
    for eid in meta["base_evidences"]:
        em = ev_q.get(eid, {})
        dtype = str(em.get("data_type", "B"))
        rows.append([
            eid,
            f"DDXPLUS_EVIDENCE_{dtype}",
            "ONLY_AFTER_PATIENT_DISCLOSURE",
            "train_fit (923032)",
            "LEAKS_IF_UNASKED_ACCESSED",
            "Guarded by PatientSimulatorView & DisclosedState; NOT_ASKED/UNKNOWN yield 0.0 log-delta",
        ])

    # 3. Forbidden target / post-diagnosis fields
    for col in sorted(FORBIDDEN_TARGET_COLUMNS):
        rows.append([
            col,
            "FORBIDDEN_TARGET_OR_HIDDEN_STATE",
            "NEVER",
            "EXCLUDED",
            "CRITICAL_TARGET_LEAKAGE",
            "Blocked at runtime by assert_no_target_columns & PatientSimulatorView isolation",
        ])

    with out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["feature_name", "category", "prediction_time_available", "fit_source", "leakage_risk", "enforcement_mechanism"])
        w.writerows(rows)
    return len(rows)


def main() -> None:
    meta = json.loads((ROOT / "artifacts" / "cache" / "ddxplus_prepared" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    print("1/6 Verifying 67-file dataset manifest & repo...")
    ds_check = verify_manifest_and_repo()
    print("2/6 Verifying patient ID overlaps across splits...")
    id_overlaps = verify_patient_id_overlaps(meta)
    print("3/6 Evaluating validate calibration & adaptive metrics across budgets (B=5,10,20)...")
    val_eval = evaluate_validate_calibration_and_adaptive(meta)
    print("4/6 Verifying API-vs-offline math parity...")
    parity = verify_api_vs_offline_parity(meta)
    print("5/6 Benchmarking 20 concurrent multi-turn workflows...")
    perf = benchmark_concurrent_workflows()
    print("6/6 Running strict socket-blocked offline verification & dependency scan...")
    offline = verify_offline_socket_isolation()
    deps = scan_dependencies_and_urls()
    fam_rows = write_feature_availability_matrix(meta)

    payload = {
        "dataset_integrity": ds_check,
        "patient_id_overlaps": id_overlaps,
        "validation_and_benchmark_audit": val_eval,
        "api_vs_offline_parity": parity,
        "concurrency_and_performance": perf,
        "offline_socket_isolation": offline,
        "dependencies_and_url_scan": deps,
        "feature_availability_matrix_rows": fam_rows,
    }
    out_p = DOC_V31 / "_v3_1_verification_results.json"
    out_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved full V3.1 verification metrics cleanly to {out_p}")


if __name__ == "__main__":
    main()
