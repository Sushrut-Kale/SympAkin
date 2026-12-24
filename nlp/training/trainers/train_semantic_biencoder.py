"""Train, calibrate, and evaluate local Bi-Encoders for Medical Semantic Matching."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("S:/SympAkin")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nlp.training.utilities.wdac_compat import disable_runtime_hub_kernels, ensure_regex_compat

ensure_regex_compat()
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
import torch
import torch.nn as nn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, precision_recall_fscore_support, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModel, AutoTokenizer, get_cosine_schedule_with_warmup

disable_runtime_hub_kernels()

from nlp.models.semantic_matching.retrieval_index import LocalBiEncoder, mean_pool_and_normalize
from nlp.training.metrics.nlp_metrics import compute_ece_and_brier
from nlp.training.utilities.reproducibility import LocalTrainingLogger, disable_external_telemetry, set_all_seeds


class SemanticPairDataset(Dataset):
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        return self.rows[idx]


def load_semantic_splits(jsonl_path: Path) -> dict[str, list[dict[str, Any]]]:
    splits: dict[str, list[dict[str, Any]]] = {"train": [], "calibration": [], "validation": []}
    with jsonl_path.open("r", encoding="utf-8") as f:
        for ln in f:
            r = json.loads(ln)
            sp = r.get("corrected_split")
            # Strictly NEVER load evaluation split during training, calibration, or model selection!
            if sp in splits:
                splits[sp].append(r)
    return splits


@torch.no_grad()
def compute_pair_cosines(
    encoder: LocalBiEncoder,
    pairs: list[dict[str, Any]],
) -> np.ndarray:
    uniq_texts: list[str] = []
    idx_map: dict[str, int] = {}
    for r in pairs:
        for col in ("text_a", "text_b"):
            t = r[col]
            if t not in idx_map:
                idx_map[t] = len(uniq_texts)
                uniq_texts.append(t)
    vecs = encoder.encode(uniq_texts, batch_size=256)
    a_idx = np.array([idx_map[r["text_a"]] for r in pairs], dtype=int)
    b_idx = np.array([idx_map[r["text_b"]] for r in pairs], dtype=int)
    sims = np.sum(vecs[a_idx] * vecs[b_idx], axis=1)
    return sims.astype(np.float64)


def evaluate_semantic_pairs(
    sims: np.ndarray,
    pairs: list[dict[str, Any]],
    threshold: float,
    calibrator: LogisticRegression | None = None,
) -> dict[str, Any]:
    y_true = np.array([int(r["label"]) for r in pairs], dtype=int)
    types = [r["pair_type"] for r in pairs]
    y_pred = (sims >= threshold).astype(int)

    p, rec, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="binary", zero_division=0)
    pr_auc = average_precision_score(y_true, sims)
    roc_auc = roc_auc_score(y_true, sims)

    hn_mask = np.array([t == "HARD_NEGATIVE" for t in types], dtype=bool)
    rn_mask = np.array([t == "RANDOM_UNRELATED_NEGATIVE" for t in types], dtype=bool)
    pos_mask = y_true == 1

    hn_fp_rate = float(np.mean(y_pred[hn_mask])) if np.any(hn_mask) else 0.0
    rn_fp_rate = float(np.mean(y_pred[rn_mask])) if np.any(rn_mask) else 0.0

    cal_metrics = {"ece_15bins": 0.0, "brier_score": 0.0, "nll": 0.0}
    if calibrator is not None:
        probs = calibrator.predict_proba(sims.reshape(-1, 1))
        cal_metrics = compute_ece_and_brier(probs, y_true, n_bins=15)

    return {
        "threshold": round(float(threshold), 4),
        "total_pairs": int(len(pairs)),
        "precision": round(float(p), 4),
        "recall": round(float(rec), 4),
        "f1": round(float(f1), 4),
        "pr_auc": round(float(pr_auc), 4),
        "roc_auc": round(float(roc_auc), 4),
        "mean_pos_cos": round(float(np.mean(sims[pos_mask])), 4),
        "mean_hard_neg_cos": round(float(np.mean(sims[hn_mask])), 4) if np.any(hn_mask) else 0.0,
        "mean_random_neg_cos": round(float(np.mean(sims[rn_mask])), 4) if np.any(rn_mask) else 0.0,
        "hard_negative_fp_rate": round(hn_fp_rate, 4),
        "hard_negative_count": int(np.sum(hn_mask)),
        "random_negative_fp_rate": round(rn_fp_rate, 4),
        "calibration_metrics": cal_metrics,
    }


def calibrate_similarity_model(
    cal_sims: np.ndarray,
    cal_pairs: list[dict[str, Any]],
) -> tuple[float, LogisticRegression, dict[str, Any]]:
    y_cal = np.array([int(r["label"]) for r in cal_pairs], dtype=int)
    hn_mask = np.array([r["pair_type"] == "HARD_NEGATIVE" for r in cal_pairs], dtype=bool)
    lr_cal = LogisticRegression(C=1.0)
    lr_cal.fit(cal_sims.reshape(-1, 1), y_cal)

    best_score = -1.0
    best_th = 0.65
    for th in np.linspace(0.35, 0.90, 56):
        pred = (cal_sims >= th).astype(int)
        f1 = f1_score(y_cal, pred, zero_division=0)
        hn_fp = float(np.mean(pred[hn_mask])) if np.any(hn_mask) else 0.0
        # Penalize high hard-negative false positives to keep medical disambiguation safe
        obj = f1 - 0.15 * hn_fp
        if obj > best_score:
            best_score = obj
            best_th = float(th)

    probs = lr_cal.predict_proba(cal_sims.reshape(-1, 1))
    cal_stats = compute_ece_and_brier(probs, y_cal, n_bins=15)
    return round(best_th, 4), lr_cal, cal_stats


def train_and_evaluate_biencoder(
    run_name: str,
    pretrained_dir: Path,
    splits: dict[str, list[dict[str, Any]]],
    output_dir: Path,
    log_dir: Path,
    epochs: int = 3,
    batch_size: int = 64,
    lr: float = 2e-5,
    max_length: int = 64,
    seed: int = 42,
    hard_neg_oversample: int = 6,
) -> dict[str, Any]:
    disable_external_telemetry()
    set_all_seeds(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = LocalTrainingLogger(log_dir, run_name)

    # 1. Zero-shot baseline on validation & calibration first
    zs_enc = LocalBiEncoder(pretrained_dir, max_length=max_length)
    zs_cal_sims = compute_pair_cosines(zs_enc, splits["calibration"])
    zs_th, zs_cal_lr, _ = calibrate_similarity_model(zs_cal_sims, splits["calibration"])
    zs_val_sims = compute_pair_cosines(zs_enc, splits["validation"])
    zs_val_metrics = evaluate_semantic_pairs(zs_val_sims, splits["validation"], zs_th, zs_cal_lr)
    del zs_enc
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    # 2. Fine-tune bi-encoder with oversampled explicit hard negatives
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    tokenizer = AutoTokenizer.from_pretrained(str(pretrained_dir), local_files_only=True, trust_remote_code=False)
    model = AutoModel.from_pretrained(str(pretrained_dir), local_files_only=True, trust_remote_code=False).to(device)

    train_rows: list[dict[str, Any]] = []
    for r in splits["train"]:
        rep = hard_neg_oversample if r["pair_type"] == "HARD_NEGATIVE" else 1
        for _ in range(rep):
            train_rows.append(r)

    def _collate(batch: list[dict[str, Any]]) -> dict[str, Any]:
        ta = tokenizer([x["text_a"] for x in batch], padding=True, truncation=True, max_length=max_length, return_tensors="pt")
        tb = tokenizer([x["text_b"] for x in batch], padding=True, truncation=True, max_length=max_length, return_tensors="pt")
        lbl = torch.tensor([1.0 if int(x["label"]) == 1 else 0.0 for x in batch], dtype=torch.float32)
        wt = torch.tensor([2.5 if x["pair_type"] == "HARD_NEGATIVE" else 1.0 for x in batch], dtype=torch.float32)
        return {"ta": ta, "tb": tb, "label": lbl, "weight": wt}

    loader = DataLoader(SemanticPairDataset(train_rows), batch_size=batch_size, shuffle=True, collate_fn=_collate)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = max(1, len(loader) * epochs)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    best_val_pr = -1.0
    best_epoch = 0
    history: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        ep_t = time.perf_counter()
        run_loss = 0.0
        n_ex = 0

        for batch in loader:
            ta = {k: v.to(device) for k, v in batch["ta"].items()}
            tb = {k: v.to(device) for k, v in batch["tb"].items()}
            lbl = batch["label"].to(device)
            wt = batch["weight"].to(device)

            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                oa = model(input_ids=ta["input_ids"], attention_mask=ta["attention_mask"])
                ob = model(input_ids=tb["input_ids"], attention_mask=tb["attention_mask"])
                ea = mean_pool_and_normalize(oa.last_hidden_state, ta["attention_mask"])
                eb = mean_pool_and_normalize(ob.last_hidden_state, tb["attention_mask"])
                cos = torch.sum(ea * eb, dim=1)
                # Weighted Cosine MSE + hard negative margin separation
                target_cos = lbl * 0.92 + (1.0 - lbl) * 0.05
                mse_loss = ((cos - target_cos) ** 2) * wt
                margin_pen = (1.0 - lbl) * torch.relu(cos - 0.35) ** 2 * wt
                loss = torch.mean(mse_loss + 0.5 * margin_pen)

            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()

            run_loss += float(loss.item()) * len(lbl)
            n_ex += len(lbl)

        # Evaluate epoch on validation
        model.eval()
        # Wrap temporarily via save/encode or direct helper
        tmp_enc = LocalBiEncoder.__new__(LocalBiEncoder)
        tmp_enc.model = model
        tmp_enc.tokenizer = tokenizer
        tmp_enc.device = device
        tmp_enc.max_length = max_length
        val_sims = compute_pair_cosines(tmp_enc, splits["validation"])
        val_res = evaluate_semantic_pairs(val_sims, splits["validation"], threshold=zs_th)
        ep_sec = round(time.perf_counter() - ep_t, 2)
        vram = round(torch.cuda.max_memory_allocated(device) / (1024 * 1024), 2) if device.type == "cuda" else 0.0

        rec = {
            "run_name": run_name,
            "epoch": epoch,
            "train_loss": round(run_loss / max(1, n_ex), 5),
            "val_pr_auc": val_res["pr_auc"],
            "val_roc_auc": val_res["roc_auc"],
            "val_f1_at_zs_th": val_res["f1"],
            "val_hard_neg_cos": val_res["mean_hard_neg_cos"],
            "epoch_seconds": ep_sec,
            "peak_vram_mb": vram,
        }
        logger.log(rec)
        history.append(rec)
        print(
            f"[Semantic:{run_name}] epoch={epoch}/{epochs} loss={rec['train_loss']:.4f} "
            f"val_pr_auc={val_res['pr_auc']:.4f} val_f1={val_res['f1']:.4f} "
            f"hn_cos={val_res['mean_hard_neg_cos']:.4f} ({ep_sec}s)",
            flush=True,
        )
        if val_res["pr_auc"] > best_val_pr:
            best_val_pr = val_res["pr_auc"]
            best_epoch = epoch
            model.save_pretrained(str(output_dir), safe_serialization=True)
            tokenizer.save_pretrained(str(output_dir))

    # Reload best checkpoint, calibrate threshold & Platt/Logistic mapping on calibration split ONLY
    best_enc = LocalBiEncoder(output_dir, max_length=max_length)
    cal_sims = compute_pair_cosines(best_enc, splits["calibration"])
    opt_th, cal_lr, cal_stats = calibrate_similarity_model(cal_sims, splits["calibration"])
    val_sims = compute_pair_cosines(best_enc, splits["validation"])
    ft_val_metrics = evaluate_semantic_pairs(val_sims, splits["validation"], opt_th, cal_lr)

    cal_payload = {
        "task": "semantic_matching",
        "method": "logistic_similarity_calibration",
        "fitted_on_split": "calibration",
        "optimal_cosine_threshold": opt_th,
        "logistic_coef": float(cal_lr.coef_[0][0]),
        "logistic_intercept": float(cal_lr.intercept_[0]),
        "calibration_split_metrics": cal_stats,
    }
    (output_dir / "calibration.json").write_text(json.dumps(cal_payload, indent=2), encoding="utf-8")

    summary = {
        "run_name": run_name,
        "pretrained_dir": str(pretrained_dir).replace("\\", "/"),
        "output_dir": str(output_dir).replace("\\", "/"),
        "zero_shot_validation": zs_val_metrics,
        "finetuned_validation": ft_val_metrics,
        "best_epoch": best_epoch,
        "total_training_seconds": round(time.perf_counter() - t_start, 2),
        "peak_vram_mb": round(torch.cuda.max_memory_allocated(device) / (1024 * 1024), 2) if device.type == "cuda" else 0.0,
        "epoch_history": history,
        "calibration": cal_payload,
    }
    (output_dir / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
