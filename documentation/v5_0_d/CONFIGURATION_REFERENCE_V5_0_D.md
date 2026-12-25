# V5.0-D YAML & Environment Configuration Reference

_Generated UTC: 2026-12-25T16:32:26.269922+00:00_

{
  "schema_version": "5.0.0-d",
  "release_id": "SYMPAKIN_MULTI_ENGINE_V5_0_D_DEV",
  "release_version": "SYMPAKIN_MULTI_ENGINE_V5_0_D_DEV",
  "default_research_mode": "LEGACY_BAYESIAN",
  "activation_policy": "RESEARCH_INTEGRATION_AVAILABLE_NOT_CLINICALLY_ACTIVATED",
  "legacy_engine_id": "ddxplus_bayesian_eig_v3",
  "default_license_profile": "unrestricted",
  "max_cached_association_bundles": 3,
  "per_engine_timeout_seconds": 5.0,
  "enable_experimental_shadow_auto_attach": false,
  "allowed_research_modes": [
    "LEGACY_BAYESIAN",
    "BAYESIAN_WITH_ASSOCIATION_SHADOW",
    "EXPANDED_ASSOCIATION_RESEARCH",
    "DDXPLUS_MODEL_COMPARISON",
    "NHAMCS_ED_RESEARCH",
    "NAMCS_AMBULATORY_RESEARCH",
    "PHENOTYPE_EXPLORATION_RESEARCH",
    "MULTI_ENGINE_RESEARCH"
  ],
  "allowed_license_profiles": [
    "unrestricted",
    "research_only"
  ],
  "blocked_license_profiles": [
    "unverified_quarantine"
  ],
  "association_cohort_default": 4,
  "question_budget_default": 15,
  "max_clarification_attempts_per_concept": 2
}
