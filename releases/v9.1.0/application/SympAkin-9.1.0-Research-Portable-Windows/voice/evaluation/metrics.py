from __future__ import annotations

import re
from typing import Any

from jiwer import cer as compute_cer, wer as compute_wer

from voice.stt.vocabulary import extract_critical_medical_facets


def normalize_transcript_for_eval(text: str) -> str:
    """Standard ASR normalization: lowercase, strip punctuation except decimal points, collapse spaces."""
    low = (text or "").lower().strip()
    low = re.sub(r"[^\w\s\.]", " ", low)
    low = re.sub(r"(?<!\d)\.(?!\d)", " ", low)
    return re.sub(r"\s+", " ", low).strip()


def evaluate_asr_predictions(
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate WER, CER, medical concept precision/recall, negation/laterality/numeric/duration preservation,
    latency percentiles (p50/p95/p99), and real-time factor cleanly across one coherent population.
    """
    if not records:
        return {"count": 0, "error": "EMPTY_POPULATION"}

    refs = [normalize_transcript_for_eval(r["reference"]) for r in records]
    hyps = [normalize_transcript_for_eval(r["hypothesis"]) for r in records]
    # Filter empty references safely
    pairs = [(ref, hyp) for ref, hyp in zip(refs, hyps) if ref]
    overall_wer = float(compute_wer([p[0] for p in pairs], [p[1] for p in pairs])) if pairs else 0.0
    overall_cer = float(compute_cer([p[0] for p in pairs], [p[1] for p in pairs])) if pairs else 0.0

    tp_c = fp_c = fn_c = 0
    neg_ref = neg_ok = 0
    lat_ref = lat_ok = 0
    num_ref = num_ok = 0
    dur_ref = dur_ok = 0
    critical_total = critical_err = 0

    for r in records:
        rf = extract_critical_medical_facets(r["reference"])
        hf = extract_critical_medical_facets(r["hypothesis"])

        r_c = set(rf["concepts"])
        h_c = set(hf["concepts"])
        tp_c += len(r_c & h_c)
        fp_c += len(h_c - r_c)
        fn_c += len(r_c - h_c)

        if r.get("critical_pair_group"):
            critical_total += 1
            if r_c != h_c or set(rf["negations"]) != set(hf["negations"]) or set(rf["laterality"]) != set(hf["laterality"]):
                critical_err += 1

        if rf["negations"]:
            neg_ref += 1
            if set(rf["negations"]).issubset(set(hf["negations"])):
                neg_ok += 1
        if rf["laterality"]:
            lat_ref += 1
            if set(rf["laterality"]) == set(hf["laterality"]):
                lat_ok += 1
        if rf["numbers"]:
            num_ref += 1
            if set(rf["numbers"]).issubset(set(hf["numbers"])):
                num_ok += 1
        if rf["durations"]:
            dur_ref += 1
            if set(rf["durations"]).issubset(set(hf["durations"])):
                dur_ok += 1

    lats = sorted(float(r.get("latency_ms", 0.0)) for r in records)
    rtfs = [float(r.get("real_time_factor", 0.0)) for r in records]
    failures = sum(1 for r in records if r.get("failed"))

    def pct(vals: list[float], p: float) -> float:
        if not vals:
            return 0.0
        idx = min(len(vals) - 1, int(round((len(vals) - 1) * p)))
        return round(vals[idx], 2)

    prec = tp_c / (tp_c + fp_c) if (tp_c + fp_c) else 1.0
    rec = tp_c / (tp_c + fn_c) if (tp_c + fn_c) else 1.0

    return {
        "count": len(records),
        "wer": round(overall_wer, 4),
        "cer": round(overall_cer, 4),
        "medical_concept_precision": round(prec, 4),
        "medical_concept_recall": round(rec, 4),
        "critical_term_error_rate": round(critical_err / critical_total, 4) if critical_total else 0.0,
        "critical_cases_tested": critical_total,
        "negation_preservation": round(neg_ok / neg_ref, 4) if neg_ref else None,
        "negation_cases": neg_ref,
        "laterality_preservation": round(lat_ok / lat_ref, 4) if lat_ref else None,
        "laterality_cases": lat_ref,
        "numeric_preservation": round(num_ok / num_ref, 4) if num_ref else None,
        "numeric_cases": num_ref,
        "duration_preservation": round(dur_ok / dur_ref, 4) if dur_ref else None,
        "duration_cases": dur_ref,
        "latency_p50_ms": pct(lats, 0.50),
        "latency_p95_ms": pct(lats, 0.95),
        "latency_p99_ms": pct(lats, 0.99),
        "mean_rtf": round(sum(rtfs) / len(rtfs), 4) if rtfs else 0.0,
        "failure_rate": round(failures / len(records), 4),
    }
