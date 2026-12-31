"""Train and calibrate local Transformer Token-Classification models for Medical NER."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from collections import defaultdict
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
from torch.utils.data import DataLoader, Dataset
from transformers import AutoConfig, AutoModelForTokenClassification, AutoTokenizer, get_cosine_schedule_with_warmup

disable_runtime_hub_kernels()

from nlp.training.datasets.ner_dataset import (
    BIO_TAGS,
    ENTITY_LABELS,
    ID_TO_TAG,
    TAG_TO_ID,
    prepare_ner_chunks,
)
from nlp.training.metrics.nlp_metrics import compute_ece_and_brier, compute_ner_span_metrics, spans_from_bio
from nlp.training.utilities.reproducibility import LocalTrainingLogger, disable_external_telemetry, set_all_seeds


class NERChunkDataset(Dataset):
    def __init__(self, chunks: list[dict[str, Any]]) -> None:
        self.chunks = chunks

    def __len__(self) -> int:
        return len(self.chunks)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        return self.chunks[idx]


def collate_ner_batch(batch: list[dict[str, Any]], pad_id: int) -> dict[str, Any]:
    max_len = max(len(x["input_ids"]) for x in batch)
    bsz = len(batch)
    input_ids = torch.full((bsz, max_len), pad_id, dtype=torch.long)
    attention_mask = torch.zeros((bsz, max_len), dtype=torch.long)
    labels = torch.full((bsz, max_len), -100, dtype=torch.long)
    sample_weights = torch.tensor([x["sample_weight"] for x in batch], dtype=torch.float32)

    for i, item in enumerate(batch):
        l = len(item["input_ids"])
        input_ids[i, :l] = torch.tensor(item["input_ids"], dtype=torch.long)
        attention_mask[i, :l] = torch.tensor(item["attention_mask"], dtype=torch.long)
        labels[i, :l] = torch.tensor(item["labels"], dtype=torch.long)

    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels,
        "sample_weights": sample_weights,
        "doc_idxs": [x["doc_idx"] for x in batch],
        "offset_mappings": [x["offset_mapping"] for x in batch],
    }


def _compute_train_class_weights(chunks: list[dict[str, Any]], num_tags: int) -> torch.Tensor:
    counts = np.zeros(num_tags, dtype=np.float64)
    for ch in chunks:
        w = float(ch["sample_weight"])
        for t in ch["labels"]:
            if t >= 0:
                counts[t] += w
    counts = np.maximum(counts, 1.0)
    # Smoothed inverse square-root class weights capped to avoid destabilizing rare tags
    inv = np.sqrt(counts.max() / counts)
    inv = np.clip(inv, 1.0, 5.0)
    inv[0] = 0.5  # Slightly downweight 'O' background tag
    inv = inv / inv.mean()
    return torch.tensor(inv, dtype=torch.float32)


@torch.no_grad()
def evaluate_ner_chunks(
    model: nn.Module,
    chunks: list[dict[str, Any]],
    docs_truth: list[dict[str, Any]],
    pad_id: int,
    device: torch.device,
    batch_size: int = 16,
    temperature: float = 1.0,
) -> dict[str, Any]:
    model.eval()
    loader = DataLoader(
        NERChunkDataset(chunks),
        batch_size=batch_size,
        shuffle=False,
        collate_fn=lambda b: collate_ner_batch(b, pad_id),
    )

    # Aggregate token probabilities per (doc_idx, (cs, ce)) across sliding windows
    doc_token_probs: list[dict[tuple[int, int], np.ndarray]] = [defaultdict(lambda: None) for _ in docs_truth]
    doc_token_counts: list[dict[tuple[int, int], int]] = [defaultdict(int) for _ in docs_truth]
    flat_probs: list[np.ndarray] = []
    flat_labels: list[np.ndarray] = []

    use_amp = device.type == "cuda"
    for batch in loader:
        inp = batch["input_ids"].to(device)
        mask = batch["attention_mask"].to(device)
        with torch.amp.autocast("cuda", enabled=use_amp, dtype=torch.float16):
            logits = model(input_ids=inp, attention_mask=mask).logits
        scaled = logits.float() / max(temperature, 1e-4)
        probs = torch.softmax(scaled, dim=-1).cpu().numpy()
        lbl_np = batch["labels"].numpy()

        for bi in range(len(batch["doc_idxs"])):
            d_idx = batch["doc_idxs"][bi]
            offs = batch["offset_mappings"][bi]
            valid_mask = lbl_np[bi] != -100
            if np.any(valid_mask):
                flat_probs.append(probs[bi][valid_mask])
                flat_labels.append(lbl_np[bi][valid_mask])
            for ti, (cs, ce) in enumerate(offs):
                if ce <= cs:
                    continue
                key = (int(cs), int(ce))
                if doc_token_probs[d_idx][key] is None:
                    doc_token_probs[d_idx][key] = probs[bi, ti].astype(np.float64)
                else:
                    doc_token_probs[d_idx][key] += probs[bi, ti].astype(np.float64)
                doc_token_counts[d_idx][key] += 1

    gold_doc_spans: list[list[tuple[int, int, str]]] = []
    pred_doc_spans: list[list[tuple[int, int, str]]] = []
    doc_outputs: list[dict[str, Any]] = []

    for d_idx, doc in enumerate(docs_truth):
        sorted_offsets = sorted(doc_token_probs[d_idx].keys())
        tags: list[str] = []
        tok_confs: list[float] = []
        for key in sorted_offsets:
            avg_p = doc_token_probs[d_idx][key] / max(1, doc_token_counts[d_idx][key])
            tag_id = int(np.argmax(avg_p))
            tags.append(ID_TO_TAG[tag_id])
            tok_confs.append(float(avg_p[tag_id]))
        p_spans = spans_from_bio(sorted_offsets, tags)
        g_spans = [tuple(x) for x in doc["gold_spans"]]
        gold_doc_spans.append(g_spans)
        pred_doc_spans.append(p_spans)
        doc_outputs.append({
            "record_id": doc["record_id"],
            "source_dataset": doc["source_dataset"],
            "gold_spans": g_spans,
            "pred_spans": p_spans,
        })

    metrics = compute_ner_span_metrics(gold_doc_spans, pred_doc_spans, ENTITY_LABELS)
    cal_metrics = {"ece_15bins": 0.0, "brier_score": 0.0, "nll": 0.0}
    if flat_probs:
        all_p = np.concatenate(flat_probs, axis=0)
        all_y = np.concatenate(flat_labels, axis=0)
        cal_metrics = compute_ece_and_brier(all_p, all_y, n_bins=15)

    return {
        "span_metrics": metrics,
        "calibration_metrics": cal_metrics,
        "doc_outputs": doc_outputs,
    }


@torch.no_grad()
def fit_temperature_on_calibration(
    model: nn.Module,
    cal_chunks: list[dict[str, Any]],
    pad_id: int,
    device: torch.device,
    batch_size: int = 16,
) -> dict[str, Any]:
    model.eval()
    loader = DataLoader(
        NERChunkDataset(cal_chunks),
        batch_size=batch_size,
        shuffle=False,
        collate_fn=lambda b: collate_ner_batch(b, pad_id),
    )
    all_logits: list[np.ndarray] = []
    all_labels: list[np.ndarray] = []
    use_amp = device.type == "cuda"
    for batch in loader:
        inp = batch["input_ids"].to(device)
        mask = batch["attention_mask"].to(device)
        with torch.amp.autocast("cuda", enabled=use_amp, dtype=torch.float16):
            logits = model(input_ids=inp, attention_mask=mask).logits.float()
        lbl = batch["labels"]
        valid = lbl != -100
        if torch.any(valid):
            all_logits.append(logits[valid].cpu().numpy())
            all_labels.append(lbl[valid].numpy())

    logits_np = np.concatenate(all_logits, axis=0).astype(np.float64)
    labels_np = np.concatenate(all_labels, axis=0).astype(int)

    def _softmax_np(x: np.ndarray) -> np.ndarray:
        mx = np.max(x, axis=1, keepdims=True)
        ex = np.exp(x - mx)
        return ex / np.sum(ex, axis=1, keepdims=True)

    before_probs = _softmax_np(logits_np)
    before_cal = compute_ece_and_brier(before_probs, labels_np, n_bins=15)

    def _nll(temp: float) -> float:
        p = _softmax_np(logits_np / temp)
        p_t = np.clip(p[np.arange(len(labels_np)), labels_np], 1e-15, 1.0)
        return float(-np.mean(np.log(p_t)))

    res = minimize_scalar(_nll, bounds=(0.3, 5.0), method="bounded")
    opt_temp = round(float(res.x), 4)
    after_probs = _softmax_np(logits_np / opt_temp)
    after_cal = compute_ece_and_brier(after_probs, labels_np, n_bins=15)

    return {
        "temperature": opt_temp,
        "calibration_tokens": int(len(labels_np)),
        "before_calibration": before_cal,
        "after_calibration": after_cal,
    }


def train_ner_model(
    run_name: str,
    pretrained_dir: Path,
    train_sources: list[tuple[Path, float]],
    eval_source_path: Path,
    output_dir: Path,
    log_dir: Path,
    epochs: int = 4,
    batch_size: int = 8,
    grad_accum: int = 2,
    lr: float = 3e-5,
    max_length: int = 256,
    stride: int = 64,
    seed: int = 42,
    use_class_weights: bool = False,
) -> dict[str, Any]:
    disable_external_telemetry()
    set_all_seeds(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = LocalTrainingLogger(log_dir, run_name)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    tokenizer = AutoTokenizer.from_pretrained(str(pretrained_dir), local_files_only=True, trust_remote_code=False)
    config = AutoConfig.from_pretrained(
        str(pretrained_dir),
        num_labels=len(BIO_TAGS),
        id2label=ID_TO_TAG,
        label2id=TAG_TO_ID,
        local_files_only=True,
        trust_remote_code=False,
    )
    model = AutoModelForTokenClassification.from_pretrained(
        str(pretrained_dir),
        config=config,
        local_files_only=True,
        trust_remote_code=False,
        ignore_mismatched_sizes=True,
    ).to(device)

    pad_id = int(tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0)

    # Strictly keep evaluation split UNTOUCHED; only load train, validation, calibration!
    train_chunks, train_docs = prepare_ner_chunks(train_sources, tokenizer, "train", max_length=max_length, stride=stride)
    val_chunks, val_docs = prepare_ner_chunks([(eval_source_path, 1.0)], tokenizer, "validation", max_length=max_length, stride=stride)
    cal_chunks, _ = prepare_ner_chunks([(eval_source_path, 1.0)], tokenizer, "calibration", max_length=max_length, stride=stride)

    train_loader = DataLoader(
        NERChunkDataset(train_chunks),
        batch_size=batch_size,
        shuffle=True,
        collate_fn=lambda b: collate_ner_batch(b, pad_id),
    )

    class_weights = _compute_train_class_weights(train_chunks, len(BIO_TAGS)).to(device) if use_class_weights else None
    loss_fn = nn.CrossEntropyLoss(weight=class_weights, ignore_index=-100, reduction="none")

    no_decay = {"bias", "LayerNorm.weight", "LayerNorm.bias"}
    grouped_params = [
        {"params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)], "weight_decay": 0.01},
        {"params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)], "weight_decay": 0.0},
    ]
    optimizer = torch.optim.AdamW(grouped_params, lr=lr)
    steps_per_epoch = max(1, math.ceil(len(train_loader) / grad_accum))
    total_steps = steps_per_epoch * epochs
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    best_f1 = -1.0
    best_epoch = 0
    best_val_result: dict[str, Any] = {}
    epoch_history: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        ep_start = time.perf_counter()
        running_loss = 0.0
        running_tokens = 0
        optimizer.zero_grad(set_to_none=True)

        for step, batch in enumerate(train_loader, start=1):
            inp = batch["input_ids"].to(device)
            mask = batch["attention_mask"].to(device)
            lbl = batch["labels"].to(device)
            sw = batch["sample_weights"].to(device)

            with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                logits = model(input_ids=inp, attention_mask=mask).logits
                tok_losses = loss_fn(logits.view(-1, len(BIO_TAGS)), lbl.view(-1)).view(lbl.shape)
                tok_weights = (lbl != -100).float() * sw.unsqueeze(1)
                denom = tok_weights.sum().clamp(min=1.0)
                loss = (tok_losses * tok_weights).sum() / denom
                scaled_loss = loss / grad_accum

            scaler.scale(scaled_loss).backward()
            if step % grad_accum == 0 or step == len(train_loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

            valid_cnt = int((lbl != -100).sum().item())
            running_loss += float(loss.item()) * max(1, valid_cnt)
            running_tokens += max(1, valid_cnt)

        train_loss = running_loss / max(1, running_tokens)
        val_res = evaluate_ner_chunks(model, val_chunks, val_docs, pad_id, device, batch_size=max(batch_size * 2, 16))
        val_f1 = val_res["span_metrics"]["micro_f1"]
        ep_sec = round(time.perf_counter() - ep_start, 2)
        peak_vram = round(torch.cuda.max_memory_allocated(device) / (1024 * 1024), 2) if device.type == "cuda" else 0.0

        ep_rec = {
            "run_name": run_name,
            "epoch": epoch,
            "train_loss": round(train_loss, 5),
            "val_micro_f1": val_f1,
            "val_macro_f1": val_res["span_metrics"]["macro_f1"],
            "val_relaxed_f1": val_res["span_metrics"]["relaxed_f1"],
            "val_symptom_f1": val_res["span_metrics"]["per_label_f1"].get("SYMPTOM", 0.0),
            "val_disease_f1": val_res["span_metrics"]["per_label_f1"].get("DISEASE", 0.0),
            "val_ece": val_res["calibration_metrics"]["ece_15bins"],
            "epoch_seconds": ep_sec,
            "peak_vram_mb": peak_vram,
        }
        logger.log(ep_rec)
        epoch_history.append(ep_rec)
        print(
            f"[NER:{run_name}] epoch={epoch}/{epochs} loss={train_loss:.4f} "
            f"val_micro_f1={val_f1:.4f} val_macro_f1={ep_rec['val_macro_f1']:.4f} "
            f"sym_f1={ep_rec['val_symptom_f1']:.4f} dis_f1={ep_rec['val_disease_f1']:.4f} "
            f"vram={peak_vram}MB ({ep_sec}s)",
            flush=True,
        )

        if val_f1 > best_f1:
            best_f1 = val_f1
            best_epoch = epoch
            best_val_result = val_res
            model.save_pretrained(str(output_dir), safe_serialization=True)
            tokenizer.save_pretrained(str(output_dir))

    # Reload best checkpoint and run temperature calibration strictly on calibration split
    best_model = AutoModelForTokenClassification.from_pretrained(str(output_dir), local_files_only=True, trust_remote_code=False).to(device)
    cal_report = fit_temperature_on_calibration(best_model, cal_chunks, pad_id, device, batch_size=max(batch_size * 2, 16))
    val_after_cal = evaluate_ner_chunks(
        best_model,
        val_chunks,
        val_docs,
        pad_id,
        device,
        batch_size=max(batch_size * 2, 16),
        temperature=cal_report["temperature"],
    )

    cal_artifact = {
        "task": "medical_ner",
        "method": "temperature_scaling",
        "fitted_on_split": "calibration",
        **cal_report,
        "validation_calibration_after_scaling": val_after_cal["calibration_metrics"],
    }
    (output_dir / "calibration.json").write_text(json.dumps(cal_artifact, indent=2), encoding="utf-8")

    # Save validation doc predictions for downstream error taxonomy analysis
    preds_path = output_dir / "validation_doc_predictions.jsonl"
    with preds_path.open("w", encoding="utf-8") as f:
        for doc_out in val_after_cal["doc_outputs"]:
            f.write(json.dumps(doc_out) + "\n")

    total_sec = round(time.perf_counter() - t_start, 2)
    peak_vram = round(torch.cuda.max_memory_allocated(device) / (1024 * 1024), 2) if device.type == "cuda" else 0.0

    summary = {
        "run_name": run_name,
        "pretrained_dir": str(pretrained_dir).replace("\\", "/"),
        "output_dir": str(output_dir).replace("\\", "/"),
        "device": str(device),
        "train_docs": len(train_docs),
        "train_chunks": len(train_chunks),
        "val_docs": len(val_docs),
        "val_chunks": len(val_chunks),
        "cal_chunks": len(cal_chunks),
        "epochs": epochs,
        "batch_size": batch_size,
        "grad_accum": grad_accum,
        "lr": lr,
        "max_length": max_length,
        "stride": stride,
        "seed": seed,
        "use_class_weights": use_class_weights,
        "best_epoch": best_epoch,
        "total_training_seconds": total_sec,
        "peak_vram_mb": peak_vram,
        "epoch_history": epoch_history,
        "best_validation_span_metrics": best_val_result["span_metrics"],
        "calibration": cal_artifact,
    }
    (output_dir / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
