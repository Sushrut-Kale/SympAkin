"""Standalone Experimental Association Question Selector (Sections 36, 37, 38).
Strictly enforces patient-answerable eligibility and NEVER labels association scores as Bayesian EIG.
"""

from __future__ import annotations

import hashlib
from typing import Any, Literal

import numpy as np

from ml.association_reasoning.candidate_index import CohortBundle
from ml.association_reasoning.schemas import QuestionSuggestion

QuestionMethod = Literal[
    "random",
    "static",
    "highest_specificity",
    "max_partition",
    "coverage_discrimination",
    "combined",
]


def suggest_association_questions(
    bundle: CohortBundle,
    candidate_indices: np.ndarray,
    already_observed_symptom_ids: set[str],
    method: QuestionMethod = "combined",
    top_n: int = 5,
) -> list[QuestionSuggestion]:
    """Select patient-answerable questions maximizing candidate discrimination without lab/imaging guesswork."""
    if len(candidate_indices) < 2 or bundle.questions_df.empty:
        return []

    # Candidate questions strictly patient-answerable, not already answered, deduplicated per canonical_symptom_id
    q_sub = bundle.questions_df[
        (bundle.questions_df["answerability_class"] == "PATIENT_ANSWERABLE")
        & (~bundle.questions_df["canonical_symptom_id"].isin(already_observed_symptom_ids))
    ]
    if q_sub.empty:
        return []

    # Prefer clinically validated / source-authored questions first per canonical_symptom_id
    q_sub = q_sub.sort_values(["is_ddxplus_validated_q", "question_id"], ascending=[False, True]).drop_duplicates("canonical_symptom_id")

    n_c = len(candidate_indices)
    sub_pos = (bundle.pos_csr[candidate_indices] > 0).astype(np.float64)
    cand_sym_counts = np.asarray(sub_pos.sum(axis=0)).ravel()

    scored_items: list[tuple[float, float, dict[str, Any]]] = []
    for row in q_sub.to_dict("records"):
        sid = str(row["canonical_symptom_id"])
        si = bundle.symptom_to_idx.get(sid)
        if si is None:
            continue
        cnt = float(cand_sym_counts[si])
        if cnt <= 0 or cnt >= n_c:
            # Does not discriminate among current candidate set
            part_ratio = 0.0
        else:
            p = cnt / n_c
            # Symmetric candidate partition score (4 * p * (1-p) peaks at 1.0 when splitting candidates 50/50)
            part_ratio = 4.0 * p * (1.0 - p)

        spec = float(bundle.idf_capped[si]) / 6.0  # normalized bounded IDF [0..1]
        cov_ratio = cnt / max(1.0, n_c)

        if method == "random":
            sc = int(hashlib.sha1(str(row["question_id"]).encode()).hexdigest()[:8], 16) / 4294967295.0
        elif method == "static":
            sc = 1.0 / (1 + len(scored_items))
        elif method == "highest_specificity":
            sc = spec if part_ratio > 0 else 0.0
        elif method == "max_partition":
            sc = part_ratio
        elif method == "coverage_discrimination":
            sc = part_ratio * cov_ratio
        elif method == "combined":
            auth_bonus = 0.15 if bool(row.get("is_ddxplus_validated_q")) else 0.0
            sc = 0.65 * part_ratio + 0.20 * spec + auth_bonus
        else:
            raise ValueError(f"Unknown question selection method '{method}'")

        if sc > 0.0 or method in ("random", "static"):
            scored_items.append((round(sc, 6), round(part_ratio, 4), row))

    # Deterministic descending score, tie-broken by question_id
    scored_items.sort(key=lambda x: (-x[0], str(x[2]["question_id"])))
    out: list[QuestionSuggestion] = []
    for sc, pr, r in scored_items[: max(1, int(top_n))]:
        out.append(QuestionSuggestion(
            question_id=str(r["question_id"]),
            normalized_question=str(r["normalized_question"]),
            canonical_symptom_id=str(r["canonical_symptom_id"]),
            answerability_class=str(r["answerability_class"]),
            score_type="ASSOCIATION_DISCRIMINATION_SCORE",
            discrimination_score=sc,
            candidate_partition_ratio=pr,
            license_profile=str(r["license_profile"]),
        ))
    return out
