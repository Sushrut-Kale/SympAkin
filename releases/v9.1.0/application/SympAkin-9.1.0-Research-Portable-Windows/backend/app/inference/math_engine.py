"""Phase 3 & 5-6 Mathematical Core: Log-space Bayesian inference, Shannon entropy, and Expected Information Gain."""

from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np


EPS = 1e-12


def log_sum_exp(log_vals: np.ndarray) -> float:
    """Numerically stable log(sum(exp(x))). Raises ValueError if all entries are -inf or non-finite."""
    arr = np.asarray(log_vals, dtype=np.float64)
    if arr.size == 0:
        raise ValueError("Cannot compute log_sum_exp on an empty array.")
    if np.any(np.isnan(arr)) or np.any(np.isposinf(arr)):
        raise ValueError("Non-finite positive-inf or NaN encountered in log probabilities.")
    m = float(np.max(arr))
    if np.isneginf(m):
        raise ValueError("All candidate log probabilities are -inf; cannot normalize.")
    return m + float(np.log(np.sum(np.exp(arr - m))))


def normalize_log_posterior(log_vals: np.ndarray) -> np.ndarray:
    """Convert unnormalized log-probabilities into a valid probability simplex summing strictly to 1.0."""
    arr = np.asarray(log_vals, dtype=np.float64)
    lse = log_sum_exp(arr)
    probs = np.exp(arr - lse)
    total = float(np.sum(probs))
    if total <= 0.0 or not np.isfinite(total):
        raise ValueError("Normalized posterior produced zero or non-finite sum.")
    return probs / total


def shannon_entropy_bits(probs: np.ndarray) -> float:
    """Compute discrete Shannon entropy H(D) = -sum P(d) log2 P(d) in bits, handling zeros safely."""
    p = np.asarray(probs, dtype=np.float64)
    if p.size == 0:
        return 0.0
    if np.any(np.isnan(p)) or np.any(p < -1e-12):
        raise ValueError("Invalid probability values passed to shannon_entropy_bits.")
    p = np.clip(p, 0.0, 1.0)
    s = float(np.sum(p))
    if s <= 0.0:
        return 0.0
    p = p / s
    mask = p > 0.0
    h = -float(np.sum(p[mask] * np.log2(p[mask])))
    return max(0.0, h)


def apply_temperature_scaling_log_probs(log_probs: np.ndarray, temperature: float) -> np.ndarray:
    """Apply temperature scaling T > 0 to log-posterior vector before softmax normalization."""
    if temperature <= 0.0 or not np.isfinite(temperature):
        raise ValueError(f"Temperature must be finite > 0, got {temperature}.")
    return normalize_log_posterior(np.asarray(log_probs, dtype=np.float64) / float(temperature))


def binary_evidence_log_likelihood(
    p_present_given_disease: np.ndarray,
    presence_status: str,
    uncertain_weight: float = 0.0,
) -> np.ndarray:
    """Compute per-disease log-likelihood delta for one binary clinical observation.

    Supports exact 6-value presence semantics:
    - PRESENT: log P(e=1 | d)
    - ABSENT: log (1 - P(e=1 | d))
    - UNCERTAIN: neutral or damped log-ratio (default 0.0 log delta -> non-informative)
    - UNKNOWN / NOT_ASKED / NOT_APPLICABLE: strictly 0.0 (no negative assumption!)
    """
    p = np.clip(np.asarray(p_present_given_disease, dtype=np.float64), EPS, 1.0 - EPS)
    st = presence_status.strip().upper()
    if st == "PRESENT":
        return np.log(p)
    if st == "ABSENT":
        return np.log(1.0 - p)
    if st == "UNCERTAIN":
        if uncertain_weight <= 0.0:
            return np.zeros_like(p, dtype=np.float64)
        # Weakly pulls toward prior blend only if explicitly configured
        return float(uncertain_weight) * (0.5 * np.log(p) + 0.5 * np.log(1.0 - p))
    if st in ("UNKNOWN", "NOT_ASKED", "NOT_APPLICABLE"):
        return np.zeros_like(p, dtype=np.float64)
    raise ValueError(f"Unsupported presence_status: {presence_status}")


def categorical_evidence_log_likelihood(
    p_value_given_disease: np.ndarray,
    presence_status: str = "PRESENT",
) -> np.ndarray:
    """Compute per-disease log-likelihood delta for a categorical/multi-choice option observation."""
    st = presence_status.strip().upper()
    if st in ("UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"):
        return np.zeros(len(p_value_given_disease), dtype=np.float64)
    p = np.clip(np.asarray(p_value_given_disease, dtype=np.float64), EPS, 1.0 - EPS)
    if st == "ABSENT":
        return np.log(1.0 - p)
    if st == "PRESENT":
        return np.log(p)
    raise ValueError(f"Unsupported presence_status: {presence_status}")


def expected_information_gain_binary_batch(
    posterior_probs: np.ndarray,
    p_yes_matrix: np.ndarray,
) -> np.ndarray:
    """Vectorized EIG computation across M binary questions and K candidate diseases.

    Args:
        posterior_probs: shape (K,), normalized posterior distribution P(D | E).
        p_yes_matrix: shape (M, K), smoothed P(Q_m = PRESENT | D = d_k).

    Returns:
        eig: shape (M,), non-negative expected reduction in Shannon entropy H(D) in bits.
    """
    p_d = np.asarray(posterior_probs, dtype=np.float64)
    if p_d.ndim != 1 or p_d.size == 0:
        raise ValueError("posterior_probs must be non-empty 1D array.")
    p_d = np.clip(p_d, 0.0, 1.0)
    p_d = p_d / float(np.sum(p_d))

    mat = np.clip(np.asarray(p_yes_matrix, dtype=np.float64), EPS, 1.0 - EPS)
    if mat.ndim != 2 or mat.shape[1] != p_d.size:
        raise ValueError(f"Shape mismatch: posterior {p_d.shape} vs p_yes_matrix {mat.shape}.")
    if mat.shape[0] == 0:
        return np.empty(0, dtype=np.float64)

    h_curr = shannon_entropy_bits(p_d)

    # Unnormalized joint weights for YES and NO outcomes: (M, K)
    w_yes = mat * p_d[None, :]
    w_no = (1.0 - mat) * p_d[None, :]

    p_yes = np.sum(w_yes, axis=1)  # (M,)
    p_no = np.sum(w_no, axis=1)    # (M,)

    # Posterior conditional distributions safely normalized
    post_yes = np.divide(w_yes, np.maximum(p_yes[:, None], EPS))
    post_no = np.divide(w_no, np.maximum(p_no[:, None], EPS))

    # Vectorized entropy calculation
    with np.errstate(divide="ignore", invalid="ignore"):
        log_yes = np.where(post_yes > EPS, np.log2(np.maximum(post_yes, EPS)), 0.0)
        log_no = np.where(post_no > EPS, np.log2(np.maximum(post_no, EPS)), 0.0)
    h_yes = -np.sum(post_yes * log_yes, axis=1)
    h_no = -np.sum(post_no * log_no, axis=1)

    expected_h = p_yes * h_yes + p_no * h_no
    eig = np.maximum(0.0, h_curr - expected_h)
    return eig


def expected_information_gain_multivalue(
    posterior_probs: np.ndarray,
    p_values_given_disease: Sequence[np.ndarray],
) -> float:
    """Compute Exact EIG = H(D) - sum_a P(a|E) H(D|E, a) for a multi-value categorical question."""
    if not p_values_given_disease:
        return 0.0
    p_d = np.asarray(posterior_probs, dtype=np.float64)
    p_d = p_d / float(np.sum(p_d))
    h_curr = shannon_entropy_bits(p_d)

    exp_h = 0.0
    for likelihood_vec in p_values_given_disease:
        lv = np.clip(np.asarray(likelihood_vec, dtype=np.float64), EPS, 1.0)
        w = lv * p_d
        p_a = float(np.sum(w))
        if p_a > EPS:
            exp_h += p_a * shannon_entropy_bits(w / p_a)
    return max(0.0, h_curr - exp_h)
