"""Strict Score Semantics Isolation & Incompatible-Fusion Prevention Guards (Section 14)."""

from __future__ import annotations

from backend.app.reasoning.schemas import ScoreType

SCORE_MATHEMATICAL_DEFINITIONS: dict[ScoreType, str] = {
    ScoreType.CLOSED_SET_MODEL_PROBABILITY: "Posterior probability normalized strictly over a closed 49-pathology simulator class set; NOT general population clinical prevalence.",
    ScoreType.SOURCE_SPECIFIC_CLASS_PROBABILITY: "Conditional ICD encounter probability inside a specific healthcare dataset (e.g., NHAMCS ED or NAMCS ambulatory); NOT transferable outside its setting.",
    ScoreType.CONDITIONAL_PHENOTYPE_FREQUENCY: "Empirical conditional frequency P(HP_j=PRESENT | OMIM_d, observed) from positive-only case series; NEVER disease probability P(d|x).",
    ScoreType.ASSOCIATION_RELEVANCE_SCORE: "Non-probabilistic weighted knowledge-graph & specificity ranking score; CANNOT be calibrated or summed into probabilities.",
    ScoreType.GRAPH_RELATIONSHIP_SUPPORT: "Count/provenance summary of curated or text-mined medical knowledge graph edges; NOT likelihood or causality.",
    ScoreType.QUESTION_INFORMATION_GAIN_BITS: "Shannon entropy reduction H(D|E) - E_a[H(D|E,a)] computed strictly from valid generative likelihoods.",
    ScoreType.HEURISTIC_QUESTION_UTILITY: "Association candidate partition utility score; incommensurable with Bayesian EIG bits.",
    ScoreType.UNSUPPORTED: "Insufficient or unmapped evidence to produce a score.",
    ScoreType.ABSTAINED: "Engine withheld a confident ranking due to sparse, conflicting, out-of-scope, or narrow-margin evidence.",
}


def validate_no_incompatible_score_combination(score_types: list[ScoreType]) -> None:
    """Explicitly reject any attempt to numerically fuse or normalize distinct incompatible score families."""
    unique = set(score_types)
    if len(unique) > 1:
        raise ValueError(
            f"SCORE_SEMANTICS_VIOLATION: Cannot fuse or numerically combine incompatible score types {[s.value for s in sorted(unique, key=lambda x: x.value)]}."
        )


def describe_score_type(st: ScoreType) -> str:
    return SCORE_MATHEMATICAL_DEFINITIONS.get(st, "Unknown score type")
