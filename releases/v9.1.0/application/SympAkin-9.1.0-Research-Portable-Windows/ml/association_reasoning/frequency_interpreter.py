"""Strict Frequency Evidence Classification & Conservative/Midpoint/Optimistic Interval Interpretation (Sections 5.2, 20, 21)."""

from __future__ import annotations

from typing import Any

# Qualitative HPO terms retained STRICTLY as qualitative ordinal labels (NOT calibrated point probabilities)
QUALITATIVE_ORDINAL_RANK: dict[str, float] = {
    "obligate": 0.95,
    "hp:0040280": 0.95,
    "veryfrequent": 0.85,
    "very frequent (99-80%)": 0.85,
    "hp:0040281": 0.85,
    "frequent": 0.65,
    "frequent (79-30%)": 0.65,
    "hp:0040282": 0.65,
    "high": 0.70,
    "occasional": 0.45,
    "occasional (29-5%)": 0.45,
    "hp:0040283": 0.45,
    "medium": 0.50,
    "veryrare": 0.25,
    "very rare (<4-1%)": 0.25,
    "hp:0040284": 0.25,
    "low": 0.30,
}


def classify_frequency_type(edge: dict[str, Any]) -> str:
    """Strictly separate measured numerical case-series ratios, interval bounds, qualitative terms, and binary edges."""
    if edge.get("probability_symptom_given_disease") is not None and not _isna(edge.get("probability_symptom_given_disease")):
        return "MEASURED_CASE_SERIES_RATIO"
    if str(edge.get("source_dataset_id") or "").lower() == "ddxplus":
        return "SYNTHETIC_SIMULATOR_ONLY"
    if edge.get("frequency_lower_bound") is not None and not _isna(edge.get("frequency_lower_bound")):
        return "AUTHORED_FREQUENCY_INTERVAL"
    etype = str(edge.get("estimate_type") or "")
    if etype in ("HPO_FREQUENCY_TERM", "CONSENSUS_LIKELIHOOD_CATEGORY") or edge.get("frequency_category"):
        return "QUALITATIVE_CATEGORY_ONLY"
    return "BINARY_OR_COOCCURRENCE_NO_FREQ"


def _isna(val: Any) -> bool:
    return val is None or val != val


def interpret_frequency_relevance(edge: dict[str, Any], interval_mode: str = "conservative_midpoint") -> tuple[float, str]:
    """Compute bounded heuristic relevance weight a(d, s) in (0, 1] without fabricating clinical probability."""
    ftype = classify_frequency_type(edge)
    if ftype == "MEASURED_CASE_SERIES_RATIO":
        val = float(edge["probability_symptom_given_disease"])
        # Bounded relevance heuristic in [0.35, 1.0] so rare empirical manifestations aren't zeroed out
        return round(min(1.0, max(0.35, 0.35 + 0.65 * val)), 4), ftype

    if ftype == "AUTHORED_FREQUENCY_INTERVAL":
        lo = float(edge["frequency_lower_bound"])
        hi = float(edge["frequency_upper_bound"]) if not _isna(edge.get("frequency_upper_bound")) else lo
        if interval_mode == "conservative":
            base = lo
        elif interval_mode == "optimistic":
            base = hi
        elif interval_mode == "conservative_midpoint":
            base = 0.65 * ((lo + hi) / 2.0) + 0.35 * lo
        else:
            base = (lo + hi) / 2.0
        return round(min(1.0, max(0.30, 0.30 + 0.70 * base)), 4), ftype

    if ftype == "QUALITATIVE_CATEGORY_ONLY":
        cat = str(edge.get("frequency_category") or "").strip().lower()
        q = QUALITATIVE_ORDINAL_RANK.get(cat, 0.50)
        return round(0.30 + 0.60 * q, 4), ftype

    if ftype == "SYNTHETIC_SIMULATOR_ONLY":
        return 0.75, ftype

    # Binary KG or literature co-occurrence has lower relevance weight than curated/quantitative evidence
    return 0.45, ftype
