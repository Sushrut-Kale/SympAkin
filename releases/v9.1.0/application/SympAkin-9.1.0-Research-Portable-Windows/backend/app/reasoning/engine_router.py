"""Stage 11: License-Aware, Scope-Enforcing Multi-Engine Router (Sections 25, 26)."""

from __future__ import annotations

from typing import Any

from backend.app.reasoning.license_guard import is_artifact_permitted
from backend.app.reasoning.schemas import (
    EngineCapabilitySpec,
    EngineCoverageReport,
    EngineRoutingDecision,
    ResearchMode,
    RoutingStatus,
)

MODE_ENGINE_MAP: dict[ResearchMode, list[str]] = {
    ResearchMode.LEGACY_BAYESIAN: ["ddxplus_bayesian_eig_v3"],
    ResearchMode.BAYESIAN_WITH_ASSOCIATION_SHADOW: [
        "ddxplus_bayesian_eig_v3",
        "association_{license}_cohort_{cohort}",
    ],
    ResearchMode.EXPANDED_ASSOCIATION_RESEARCH: [
        "association_{license}_cohort_{cohort}",
        "knowledge_graph_v5",
    ],
    ResearchMode.DDXPLUS_MODEL_COMPARISON: [
        "ddxplus_bayesian_eig_v3",
        "ddxplus_mixed_parent_nb_v5c",
        "ddxplus_logreg_v5c",
        "ddxplus_lightgbm_v5c",
    ],
    ResearchMode.NHAMCS_ED_RESEARCH: [
        "nhamcs_ed_nb_v5c",
        "nhamcs_ed_logreg_v5c",
        "nhamcs_ed_lightgbm_v5c",
    ],
    ResearchMode.NAMCS_AMBULATORY_RESEARCH: [
        "namcs_ambulatory_nb_v5c",
    ],
    ResearchMode.PHENOTYPE_EXPLORATION_RESEARCH: [
        "phenopacket_conditional_phenotype_v5c",
        "association_{license}_cohort_{cohort}",
    ],
    ResearchMode.MULTI_ENGINE_RESEARCH: [
        "ddxplus_bayesian_eig_v3",
        "ddxplus_mixed_parent_nb_v5c",
        "nhamcs_ed_nb_v5c",
        "namcs_ambulatory_nb_v5c",
        "phenopacket_conditional_phenotype_v5c",
        "association_{license}_cohort_{cohort}",
        "knowledge_graph_v5",
    ],
}


def resolve_candidate_engines_for_mode(
    mode: ResearchMode,
    license_profile: str,
    association_cohort: int = 4,
) -> list[str]:
    out = []
    for pat in MODE_ENGINE_MAP[mode]:
        out.append(pat.format(license=license_profile, cohort=int(association_cohort)))
    return out


def route_engines(
    requested_mode: ResearchMode,
    session_license: str,
    capabilities: dict[str, EngineCapabilitySpec],
    coverages: dict[str, EngineCoverageReport],
    association_cohort: int = 4,
    explicit_setting: str | None = None,
) -> list[EngineRoutingDecision]:
    """Produce deterministic, explainable routing decisions across ALL registered engines."""
    target_ids = set(resolve_candidate_engines_for_mode(requested_mode, session_license, association_cohort))
    decisions: list[EngineRoutingDecision] = []

    for eid in sorted(capabilities.keys()):
        spec = capabilities[eid]
        cov = coverages.get(eid)
        cov_ratio = cov.projection_coverage if cov else 0.0

        perm, lic_reason = is_artifact_permitted(session_license, spec.license)
        if not perm:
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_LICENSE, eligible=False,
                reason=lic_reason, license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if eid not in target_ids:
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.RESEARCH_MODE_REQUIRED, eligible=False,
                reason=f"Engine '{eid}' excluded under research_mode={requested_mode.value}; explicit mode authorization required.",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        # Never infer ED or Ambulatory setting purely from symptoms! Require explicit mode/setting compatibility.
        if eid.startswith("nhamcs_") and requested_mode not in (ResearchMode.NHAMCS_ED_RESEARCH, ResearchMode.MULTI_ENGINE_RESEARCH):
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_SCOPE, eligible=False,
                reason="NHAMCS ED scope requires explicit NHAMCS_ED_RESEARCH or MULTI_ENGINE_RESEARCH authorization.",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if explicit_setting == "AMBULATORY" and eid.startswith("nhamcs_"):
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_SCOPE, eligible=False,
                reason="ED-scoped NHAMCS model blocked in explicit AMBULATORY setting (domain confounding AUROC=0.9984).",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if explicit_setting == "ED" and eid.startswith("namcs_"):
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_SCOPE, eligible=False,
                reason="Ambulatory-scoped NAMCS model blocked in explicit ED setting (domain confounding AUROC=0.9984).",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if eid.startswith("nhamcs_") and cov and not cov.required_feature_available:
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_FEATURES, eligible=False,
                reason="Missing required NAMCS_RFV or CLINICAL:PAIN_SCORE ED intake features (will not infer ED class from DDX E_* alone).",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if eid.startswith("namcs_") and cov and not cov.required_feature_available:
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_FEATURES, eligible=False,
                reason="Missing required NAMCS_RFV ambulatory features.",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if eid == "phenopacket_conditional_phenotype_v5c" and cov and not cov.required_feature_available:
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_FEATURES, eligible=False,
                reason="Requires >=1 confirmed HPO term (HP:*) for positive-only OMIM phenotype lookup.",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        if "association_" in eid and cov and cov.confirmed_observation_count > 0 and cov.supported_observation_count == 0:
            decisions.append(EngineRoutingDecision(
                engine_id=eid, status=RoutingStatus.INELIGIBLE_MAPPING, eligible=False,
                reason="No confirmed observation projected to canonical CANSYM_* symptom nodes.",
                license_profile=spec.license, projection_coverage=cov_ratio,
            ))
            continue

        decisions.append(EngineRoutingDecision(
            engine_id=eid, status=RoutingStatus.ELIGIBLE, eligible=True,
            reason=f"Authorized for mode={requested_mode.value} with verified artifact checksum & license={spec.license}.",
            license_profile=spec.license, projection_coverage=cov_ratio,
        ))
    return decisions
