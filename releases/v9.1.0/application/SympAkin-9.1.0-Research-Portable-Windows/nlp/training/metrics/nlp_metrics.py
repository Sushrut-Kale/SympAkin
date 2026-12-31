"""Stage 7, 14, 15 & 26: Exact-Span NER, Semantic Retrieval, Hard-Negative & Calibration Metrics."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np


def spans_from_bio(tokens_offsets: list[tuple[int, int]], tags: list[str]) -> list[tuple[int, int, str]]:
    """Decode BIO sequence back to exact original character spans (start, end, label)."""
    spans: list[tuple[int, int, str]] = []
    cur_lbl: str | None = None
    cur_s: int | None = None
    cur_e: int | None = None

    for (cs, ce), tag in zip(tokens_offsets, tags):
        if cs >= ce:
            if cur_lbl is not None and cur_s is not None and cur_e is not None:
                spans.append((cur_s, cur_e, cur_lbl))
                cur_lbl = cur_s = cur_e = None
            continue
        if tag.startswith("B-"):
            if cur_lbl is not None and cur_s is not None and cur_e is not None:
                spans.append((cur_s, cur_e, cur_lbl))
            cur_lbl = tag[2:]
            cur_s, cur_e = cs, ce
        elif tag.startswith("I-") and cur_lbl == tag[2:]:
            cur_e = ce
        elif tag.startswith("I-") and cur_lbl is None:
            # Repair orphan I- tag strictly as span start
            cur_lbl = tag[2:]
            cur_s, cur_e = cs, ce
        else:
            if cur_lbl is not None and cur_s is not None and cur_e is not None:
                spans.append((cur_s, cur_e, cur_lbl))
            cur_lbl = cur_s = cur_e = None

    if cur_lbl is not None and cur_s is not None and cur_e is not None:
        spans.append((cur_s, cur_e, cur_lbl))
    return spans


def compute_ner_span_metrics(
    gold_doc_spans: list[list[tuple[int, int, str]]],
    pred_doc_spans: list[list[tuple[int, int, str]]],
    all_labels: tuple[str, ...],
) -> dict[str, Any]:
    tp, fp, fn = 0, 0, 0
    rel_tp = 0
    boundary_err = 0
    type_err = 0
    per_lbl = {l: [0, 0, 0] for l in all_labels}

    for g_list, p_list in zip(gold_doc_spans, pred_doc_spans):
        g_map = {(s, e): l for s, e, l in g_list}
        p_map = {(s, e): l for s, e, l in p_list}

        for sp, pl in p_map.items():
            if sp in g_map and g_map[sp] == pl:
                tp += 1
                if pl in per_lbl:
                    per_lbl[pl][0] += 1
            else:
                fp += 1
                if pl in per_lbl:
                    per_lbl[pl][1] += 1
                if sp in g_map and g_map[sp] != pl:
                    type_err += 1
                elif any(max(sp[0], gs[0]) < min(sp[1], gs[1]) and gl == pl for gs, gl in g_map.items()):
                    rel_tp += 1
                    boundary_err += 1

        for sp, gl in g_map.items():
            if not (sp in p_map and p_map[sp] == gl):
                fn += 1
                if gl in per_lbl:
                    per_lbl[gl][2] += 1

    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    rp = (tp + rel_tp) / max(1, tp + fp)
    rr = (tp + rel_tp) / max(1, tp + fn)
    rf1 = 2 * rp * rr / max(1e-9, rp + rr)

    per_f1 = {}
    for l, (ltp, lfp, lfn) in per_lbl.items():
        lp = ltp / max(1, ltp + lfp)
        lr = ltp / max(1, ltp + lfn)
        per_f1[l] = round(2 * lp * lr / max(1e-9, lp + lr), 4) if (ltp + lfp + lfn) > 0 else 0.0
    macro = sum(per_f1.values()) / max(1, len(per_f1))

    return {
        "exact_tp": tp, "exact_fp": fp, "exact_fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "micro_f1": round(f1, 4),
        "relaxed_f1": round(rf1, 4),
        "macro_f1": round(macro, 4),
        "boundary_overlap_errors": boundary_err,
        "entity_type_confusions": type_err,
        "per_label_f1": per_f1,
    }


def compute_ece_and_brier(probs: np.ndarray, labels: np.ndarray, n_bins: int = 15) -> dict[str, float]:
    """Compute multiclass or binary NLL, Brier, and 15-bin Expected Calibration Error."""
    p = np.asarray(probs, dtype=np.float64)
    y = np.asarray(labels, dtype=int)
    if p.ndim == 1:
        p2 = np.column_stack([1.0 - p, p])
    else:
        p2 = p
    conf = np.max(p2, axis=1)
    pred = np.argmax(p2, axis=1)
    acc = (pred == y).astype(np.float64)

    one_hot = np.zeros_like(p2)
    one_hot[np.arange(len(y)), y] = 1.0
    brier = float(np.mean(np.sum((p2 - one_hot) ** 2, axis=1)))
    p_true = np.clip(p2[np.arange(len(y)), y], 1e-15, 1.0)
    nll = float(-np.mean(np.log(p_true)))

    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for b in range(n_bins):
        lo, hi = edges[b], edges[b + 1]
        m = (conf >= lo) & (conf <= hi if b == n_bins - 1 else conf < hi)
        if np.any(m):
            ece += (np.sum(m) / len(y)) * abs(float(np.mean(acc[m])) - float(np.mean(conf[m])))
    return {"ece_15bins": round(ece, 5), "brier_score": round(brier, 5), "nll": round(nll, 5)}
