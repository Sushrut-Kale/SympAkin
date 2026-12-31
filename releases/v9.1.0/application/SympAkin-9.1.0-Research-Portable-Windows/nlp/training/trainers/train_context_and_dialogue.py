"""Train & compare Context (Assertion/Experiencer/Temporality), Multi-Task, and Dialogue Answer models.

IMPORTANT: Clinical context & answer_understanding datasets use LOCAL_WEAK_SUPERVISION_1.0.0 labels
because no independently human-annotated patient-dialogue context corpus is locally available.
All validation numbers are strictly reported as weak-label agreement metrics, never gold clinical accuracy.
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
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
from scipy.optimize import minimize_scalar
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer, get_cosine_schedule_with_warmup

disable_runtime_hub_kernels()

from nlp.training.metrics.nlp_metrics import compute_ece_and_brier
from nlp.training.utilities.reproducibility import LocalTrainingLogger, disable_external_telemetry, set_all_seeds

ASSERTION_LABELS = ["PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN"]
EXPERIENCER_LABELS = ["PATIENT", "FAMILY_MEMBER", "OTHER_PERSON"]
TEMPORALITY_LABELS = ["CURRENT", "HISTORICAL", "HYPOTHETICAL"]
ANSWER_LABELS = ["POSITIVE_OR_INFORMATIVE", "NEGATIVE_ANSWER", "UNCERTAIN"]


def _extract_entity_window(text: str, start: int, end: int, radius: int = 160) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    prefix = text[lo:start]
    ent = text[start:end]
    suffix = text[end:hi]
    return f"{prefix} [ENT] {ent} [/ENT] {suffix}".strip()


def load_context_cue_examples(jsonl_path: Path) -> dict[str, list[dict[str, Any]]]:
    splits: dict[str, list[dict[str, Any]]] = {"train": [], "calibration": [], "validation": []}
    with jsonl_path.open("r", encoding="utf-8") as f:
        for ln in f:
            doc = json.loads(ln)
            sp = doc.get("corrected_split")
            if sp not in splits:
                continue
            ent_map = {e["entity_id"]: e for e in doc.get("entities", [])}
            txt = doc["text"]
            for cue in doc.get("context_cues", []):
                ent = ent_map.get(cue.get("entity_id"))
                if not ent:
                    continue
                ass = cue.get("assertion", "PRESENT")
                exp = cue.get("experiencer", "PATIENT")
                tmp = cue.get("temporality", "CURRENT")
                if ass not in ASSERTION_LABELS or exp not in EXPERIENCER_LABELS or tmp not in TEMPORALITY_LABELS:
                    continue
                win = _extract_entity_window(txt, int(ent["start"]), int(ent["end"]))
                splits[sp].append({
                    "record_id": doc["record_id"],
                    "entity_text": ent["text"],
                    "window_text": win,
                    "full_text": txt,
                    "start": int(ent["start"]),
                    "end": int(ent["end"]),
                    "assertion": ass,
                    "experiencer": exp,
                    "temporality": tmp,
                })
    return splits


def load_answer_examples(jsonl_path: Path) -> dict[str, list[dict[str, Any]]]:
    splits: dict[str, list[dict[str, Any]]] = {"train": [], "calibration": [], "validation": []}
    with jsonl_path.open("r", encoding="utf-8") as f:
        for ln in f:
            rec = json.loads(ln)
            sp = rec.get("corrected_split")
            if sp not in splits:
                continue
            cat = rec.get("inferred_answer_category")
            if cat not in ANSWER_LABELS:
                continue
            dq = (rec.get("doctor_question") or "").strip()[:180]
            pr = (rec.get("patient_response") or "").strip()[:320]
            splits[sp].append({
                "record_id": rec["record_id"],
                "doctor_question": dq,
                "patient_response": pr,
                "combined_text": f"Q: {dq} || A: {pr}",
                "label": cat,
            })
    return splits


def train_tfidf_linear_baseline(
    train_texts: list[str],
    train_y: list[int],
    val_texts: list[str],
    val_y: list[int],
    cal_texts: list[str],
    cal_y: list[int],
    labels: list[str],
    out_dir: Path,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    vec = TfidfVectorizer(ngram_range=(1, 3), max_features=20000, sublinear_tf=True)
    X_tr = vec.fit_transform(train_texts)
    X_val = vec.transform(val_texts)
    clf = LogisticRegression(max_iter=1000, class_weight="balanced", C=1.5)
    clf.fit(X_tr, train_y)

    # Save weights cleanly as NumPy .npz + vocab JSON (zero pickle!)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out_dir / "weights.npz",
        coef=clf.coef_.astype(np.float32),
        intercept=clf.intercept_.astype(np.float32),
        idf=vec.idf_.astype(np.float32),
        classes=clf.classes_.astype(np.int64),
    )
    (out_dir / "tfidf_vocab.json").write_text(
        json.dumps({"vocabulary": {str(k): int(v) for k, v in vec.vocabulary_.items()}, "labels": labels}),
        encoding="utf-8",
    )

    val_probs = clf.predict_proba(X_val)
    # Handle edge case if a rare class wasn't in train_y
    full_probs = np.full((len(val_y), len(labels)), 1e-6, dtype=np.float64)
    for col_i, cls_idx in enumerate(clf.classes_):
        full_probs[:, int(cls_idx)] = val_probs[:, col_i]
    full_probs /= full_probs.sum(axis=1, keepdims=True)
    val_pred = np.argmax(full_probs, axis=1)

    cal_stats = compute_ece_and_brier(full_probs, np.array(val_y, dtype=int), n_bins=15)
    return {
        "model_type": "TFIDF_LOGISTIC_REGRESSION",
        "accuracy": round(float(accuracy_score(val_y, val_pred)), 4),
        "macro_f1": round(float(f1_score(val_y, val_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(val_y, val_pred, average="weighted", zero_division=0)), 4),
        "calibration_metrics": cal_stats,
        "train_seconds": round(time.perf_counter() - t0, 3),
        "artifact_dir": str(out_dir).replace("\\", "/"),
    }


def _softmax_np(logits: np.ndarray) -> np.ndarray:
    mx = np.max(logits, axis=1, keepdims=True)
    ex = np.exp(logits - mx)
    return ex / np.sum(ex, axis=1, keepdims=True)


def train_sequence_classifier(
    run_name: str,
    pretrained_dir: Path,
    train_texts: list[str],
    train_y: list[int],
    cal_texts: list[str],
    cal_y: list[int],
    val_texts: list[str],
    val_y: list[int],
    labels: list[str],
    output_dir: Path,
    log_dir: Path,
    epochs: int = 3,
    batch_size: int = 32,
    lr: float = 3e-5,
    max_length: int = 160,
    seed: int = 42,
) -> dict[str, Any]:
    disable_external_telemetry()
    set_all_seeds(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = LocalTrainingLogger(log_dir, run_name)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    tokenizer = AutoTokenizer.from_pretrained(str(pretrained_dir), local_files_only=True, trust_remote_code=False)
    id2label = {i: lbl for i, lbl in enumerate(labels)}
    label2id = {lbl: i for i, lbl in enumerate(labels)}
    model = AutoModelForSequenceClassification.from_pretrained(
        str(pretrained_dir),
        num_labels=len(labels),
        id2label=id2label,
        label2id=label2id,
        local_files_only=True,
        trust_remote_code=False,
    ).to(device)

    class _SeqDS(Dataset):
        def __init__(self, txts: list[str], ys: list[int]) -> None:
            self.txts = txts
            self.ys = ys

        def __len__(self) -> int:
            return len(self.txts)

        def __getitem__(self, idx: int) -> tuple[str, int]:
            return self.txts[idx], self.ys[idx]

    def _collate(batch: list[tuple[str, int]]) -> dict[str, Any]:
        enc = tokenizer([b[0] for b in batch], padding=True, truncation=True, max_length=max_length, return_tensors="pt")
        enc["labels"] = torch.tensor([b[1] for b in batch], dtype=torch.long)
        return enc

    # Smoothed inverse square-root class weights on train ONLY
    counts = np.bincount(np.array(train_y, dtype=int), minlength=len(labels)).astype(np.float64)
    counts = np.maximum(counts, 1.0)
    cw = np.clip(np.sqrt(counts.max() / counts), 1.0, 4.0)
    cw = cw / cw.mean()
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(cw, dtype=torch.float32, device=device))

    tr_loader = DataLoader(_SeqDS(train_texts, train_y), batch_size=batch_size, shuffle=True, collate_fn=_collate)
    val_loader = DataLoader(_SeqDS(val_texts, val_y), batch_size=batch_size * 2, shuffle=False, collate_fn=_collate)
    cal_loader = DataLoader(_SeqDS(cal_texts, cal_y), batch_size=batch_size * 2, shuffle=False, collate_fn=_collate)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = max(1, len(tr_loader) * epochs)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    def _eval_logits(loader: DataLoader) -> tuple[np.ndarray, np.ndarray]:
        model.eval()
        lg, ys = [], []
        with torch.no_grad():
            for b in loader:
                inp = b["input_ids"].to(device)
                msk = b["attention_mask"].to(device)
                with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                    out = model(input_ids=inp, attention_mask=msk).logits
                lg.append(out.float().cpu().numpy())
                ys.append(b["labels"].numpy())
        return np.vstack(lg).astype(np.float64), np.concatenate(ys).astype(int)

    best_f1 = -1.0
    best_epoch = 0
    t_start = time.perf_counter()
    for epoch in range(1, epochs + 1):
        model.train()
        run_loss = 0.0
        n_ex = 0
        for b in tr_loader:
            inp = b["input_ids"].to(device)
            msk = b["attention_mask"].to(device)
            lbl = b["labels"].to(device)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                logits = model(input_ids=inp, attention_mask=msk).logits
                loss = loss_fn(logits, lbl)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            run_loss += float(loss.item()) * len(lbl)
            n_ex += len(lbl)

        v_logits, v_ys = _eval_logits(val_loader)
        v_pred = np.argmax(v_logits, axis=1)
        mf1 = float(f1_score(v_ys, v_pred, average="macro", zero_division=0))
        wf1 = float(f1_score(v_ys, v_pred, average="weighted", zero_division=0))
        acc = float(accuracy_score(v_ys, v_pred))
        logger.log({
            "run_name": run_name,
            "epoch": epoch,
            "train_loss": round(run_loss / max(1, n_ex), 5),
            "val_macro_f1": round(mf1, 4),
            "val_weighted_f1": round(wf1, 4),
            "val_accuracy": round(acc, 4),
        })
        print(f"[Seq:{run_name}] ep={epoch}/{epochs} loss={run_loss/max(1,n_ex):.4f} acc={acc:.4f} mf1={mf1:.4f}", flush=True)
        if mf1 > best_f1:
            best_f1 = mf1
            best_epoch = epoch
            model.save_pretrained(str(output_dir), safe_serialization=True)
            tokenizer.save_pretrained(str(output_dir))

    # Reload best and fit temperature on calibration split
    best_m = AutoModelForSequenceClassification.from_pretrained(str(output_dir), local_files_only=True, trust_remote_code=False).to(device)
    model = best_m
    c_logits, c_ys = _eval_logits(cal_loader)
    res = minimize_scalar(
        lambda t: float(-np.mean(np.log(np.clip(_softmax_np(c_logits / t)[np.arange(len(c_ys)), c_ys], 1e-15, 1.0)))),
        bounds=(0.3, 5.0),
        method="bounded",
    )
    opt_temp = round(float(res.x), 4)
    v_logits, v_ys = _eval_logits(val_loader)
    v_probs = _softmax_np(v_logits / opt_temp)
    v_pred = np.argmax(v_probs, axis=1)
    cal_metrics = compute_ece_and_brier(v_probs, v_ys, n_bins=15)

    cal_info = {
        "task": run_name,
        "method": "temperature_scaling",
        "fitted_on_split": "calibration",
        "temperature": opt_temp,
        "validation_calibration": cal_metrics,
    }
    (output_dir / "calibration.json").write_text(json.dumps(cal_info, indent=2), encoding="utf-8")

    return {
        "run_name": run_name,
        "model_type": "TRANSFORMER_DISTILBERT",
        "labels": labels,
        "best_epoch": best_epoch,
        "accuracy": round(float(accuracy_score(v_ys, v_pred)), 4),
        "macro_f1": round(float(f1_score(v_ys, v_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(v_ys, v_pred, average="weighted", zero_division=0)), 4),
        "calibration_metrics": cal_metrics,
        "temperature": opt_temp,
        "train_seconds": round(time.perf_counter() - t_start, 2),
        "output_dir": str(output_dir).replace("\\", "/"),
    }


def train_multitask_context_model(
    pretrained_dir: Path,
    ctx_splits: dict[str, list[dict[str, Any]]],
    output_dir: Path,
    log_dir: Path,
    epochs: int = 4,
    batch_size: int = 32,
    lr: float = 3e-5,
    max_length: int = 160,
    seed: int = 42,
) -> dict[str, Any]:
    """Train a shared DistilBERT encoder with 3 context heads (assertion, experiencer, temporality)."""
    disable_external_telemetry()
    set_all_seeds(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = LocalTrainingLogger(log_dir, "multitask_context")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    tokenizer = AutoTokenizer.from_pretrained(str(pretrained_dir), local_files_only=True, trust_remote_code=False)
    backbone = AutoModel.from_pretrained(str(pretrained_dir), local_files_only=True, trust_remote_code=False).to(device)
    hid = int(backbone.config.hidden_size if hasattr(backbone.config, "hidden_size") else backbone.config.dim)

    class _MTHead(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.backbone = backbone
            self.drop = nn.Dropout(0.15)
            self.head_ass = nn.Linear(hid, len(ASSERTION_LABELS))
            self.head_exp = nn.Linear(hid, len(EXPERIENCER_LABELS))
            self.head_tmp = nn.Linear(hid, len(TEMPORALITY_LABELS))

        def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
            out = self.backbone(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state[:, 0, :]
            h = self.drop(out)
            return self.head_ass(h), self.head_exp(h), self.head_tmp(h)

    model = _MTHead().to(device)
    a2i = {l: i for i, l in enumerate(ASSERTION_LABELS)}
    e2i = {l: i for i, l in enumerate(EXPERIENCER_LABELS)}
    t2i = {l: i for i, l in enumerate(TEMPORALITY_LABELS)}

    class _DS(Dataset):
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self.rows = rows

        def __len__(self) -> int:
            return len(self.rows)

        def __getitem__(self, idx: int) -> dict[str, Any]:
            return self.rows[idx]

    def _collate(batch: list[dict[str, Any]]) -> dict[str, Any]:
        enc = tokenizer([b["window_text"] for b in batch], padding=True, truncation=True, max_length=max_length, return_tensors="pt")
        enc["y_ass"] = torch.tensor([a2i[b["assertion"]] for b in batch], dtype=torch.long)
        enc["y_exp"] = torch.tensor([e2i[b["experiencer"]] for b in batch], dtype=torch.long)
        enc["y_tmp"] = torch.tensor([t2i[b["temporality"]] for b in batch], dtype=torch.long)
        return enc

    tr_loader = DataLoader(_DS(ctx_splits["train"]), batch_size=batch_size, shuffle=True, collate_fn=_collate)
    val_loader = DataLoader(_DS(ctx_splits["validation"]), batch_size=batch_size * 2, shuffle=False, collate_fn=_collate)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(0.1 * len(tr_loader) * epochs)), num_training_steps=max(1, len(tr_loader) * epochs))
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))
    ce = nn.CrossEntropyLoss()

    best_mean_f1 = -1.0
    best_metrics: dict[str, Any] = {}
    t_start = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        r_loss = 0.0
        n_ex = 0
        for b in tr_loader:
            inp = b["input_ids"].to(device)
            msk = b["attention_mask"].to(device)
            ya, ye, yt = b["y_ass"].to(device), b["y_exp"].to(device), b["y_tmp"].to(device)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                la, le, lt = model(inp, msk)
                loss = ce(la, ya) + 0.5 * ce(le, ye) + 0.5 * ce(lt, yt)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            r_loss += float(loss.item()) * len(ya)
            n_ex += len(ya)

        model.eval()
        preds_a, trues_a, preds_e, trues_e, preds_t, trues_t = [], [], [], [], [], []
        with torch.no_grad():
            for b in val_loader:
                inp = b["input_ids"].to(device)
                msk = b["attention_mask"].to(device)
                with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                    la, le, lt = model(inp, msk)
                preds_a.append(torch.argmax(la, dim=-1).cpu().numpy())
                preds_e.append(torch.argmax(le, dim=-1).cpu().numpy())
                preds_t.append(torch.argmax(lt, dim=-1).cpu().numpy())
                trues_a.append(b["y_ass"].numpy())
                trues_e.append(b["y_exp"].numpy())
                trues_t.append(b["y_tmp"].numpy())

        pa, ta = np.concatenate(preds_a), np.concatenate(trues_a)
        pe, te = np.concatenate(preds_e), np.concatenate(trues_e)
        pt, tt = np.concatenate(preds_t), np.concatenate(trues_t)
        fa = float(f1_score(ta, pa, average="macro", zero_division=0))
        fe = float(f1_score(te, pe, average="macro", zero_division=0))
        ft = float(f1_score(tt, pt, average="macro", zero_division=0))
        mean_f1 = (fa + fe + ft) / 3.0
        logger.log({"run": "multitask_context", "epoch": epoch, "loss": round(r_loss / max(1, n_ex), 4), "ass_mf1": round(fa, 4), "exp_mf1": round(fe, 4), "tmp_mf1": round(ft, 4)})
        if mean_f1 > best_mean_f1:
            best_mean_f1 = mean_f1
            best_metrics = {
                "assertion_macro_f1": round(fa, 4),
                "assertion_accuracy": round(float(accuracy_score(ta, pa)), 4),
                "experiencer_macro_f1": round(fe, 4),
                "experiencer_accuracy": round(float(accuracy_score(te, pe)), 4),
                "temporality_macro_f1": round(ft, 4),
                "temporality_accuracy": round(float(accuracy_score(tt, pt)), 4),
                "mean_macro_f1": round(mean_f1, 4),
            }
            # Save backbone safetensors + linear heads cleanly as safetensors
            from safetensors.torch import save_file
            model.backbone.save_pretrained(str(output_dir), safe_serialization=True)
            tokenizer.save_pretrained(str(output_dir))
            save_file(
                {
                    "head_ass.weight": model.head_ass.weight.detach().cpu().contiguous(),
                    "head_ass.bias": model.head_ass.bias.detach().cpu().contiguous(),
                    "head_exp.weight": model.head_exp.weight.detach().cpu().contiguous(),
                    "head_exp.bias": model.head_exp.bias.detach().cpu().contiguous(),
                    "head_tmp.weight": model.head_tmp.weight.detach().cpu().contiguous(),
                    "head_tmp.bias": model.head_tmp.bias.detach().cpu().contiguous(),
                },
                str(output_dir / "multitask_heads.safetensors"),
            )

    return {
        "model_type": "MULTITASK_DISTILBERT",
        "train_seconds": round(time.perf_counter() - t_start, 2),
        "best_validation": best_metrics,
        "output_dir": str(output_dir).replace("\\", "/"),
    }
