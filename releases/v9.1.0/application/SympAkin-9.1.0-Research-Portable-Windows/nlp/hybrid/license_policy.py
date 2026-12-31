"""Strict Model & Terminology License Inheritance Enforcement (V4.0-D Section 9)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RuntimeProfilePolicy:
    profile_name: str
    allowed_data_tiers: tuple[str, ...]
    allow_biomedbert_ner: bool
    allow_semantic_encoder: bool
    allow_research_retrieval_index: bool
    allow_assertion_transformer: bool
    allow_dialogue_transformer: bool
    notes: str


LICENSE_PROFILES: dict[str, RuntimeProfilePolicy] = {
    "unrestricted": RuntimeProfilePolicy(
        profile_name="unrestricted",
        allowed_data_tiers=("unrestricted",),
        allow_biomedbert_ner=False,
        allow_semantic_encoder=False,
        allow_research_retrieval_index=False,
        allow_assertion_transformer=True,
        allow_dialogue_transformer=True,
        notes=(
            "Blocks ner_medical (MedMentions/UMLS) and semantic_encoder (CHV) as research_only. "
            "Permits deterministic V4.0-B NER + unrestricted BM25/Exact/Fuzzy index (11,730 entries) "
            "+ unrestricted DistilBERT dialogue/assertion models."
        ),
    ),
    "research_only": RuntimeProfilePolicy(
        profile_name="research_only",
        allowed_data_tiers=("unrestricted", "research_only"),
        allow_biomedbert_ner=True,
        allow_semantic_encoder=True,
        allow_research_retrieval_index=True,
        allow_assertion_transformer=True,
        allow_dialogue_transformer=True,
        notes=(
            "Permits full V4.0-D hybrid stack (BiomedBERT NER + BGE-small semantic retrieval + "
            "research retrieval index + DistilBERT assertion/dialogue + V4.0-B deterministic rules) "
            "strictly for research & internal evaluation."
        ),
    ),
}


class LicenseViolationError(PermissionError):
    """Raised if code attempts to activate a research-only artifact under an unrestricted runtime."""


def get_runtime_policy(profile: str) -> RuntimeProfilePolicy:
    key = (profile or "").strip().lower()
    if key not in LICENSE_PROFILES:
        raise ValueError(f"Unsupported runtime license profile '{profile}'. Permitted: {list(LICENSE_PROFILES)}")
    return LICENSE_PROFILES[key]


def audit_model_eligibility(profile: str) -> dict[str, Any]:
    pol = get_runtime_policy(profile)
    return {
        "profile": pol.profile_name,
        "allowed_data_tiers": list(pol.allowed_data_tiers),
        "components": {
            "v4_0_b_deterministic_rules": True,
            "ner_medical_biomedbert": pol.allow_biomedbert_ner,
            "semantic_encoder_bge_small": pol.allow_semantic_encoder,
            "retrieval_index_unrestricted": True,
            "retrieval_index_research": pol.allow_research_retrieval_index,
            "clinical_context_assertion_distilbert": pol.allow_assertion_transformer,
            "dialogue_answer_distilbert": pol.allow_dialogue_transformer,
        },
        "notes": pol.notes,
    }
