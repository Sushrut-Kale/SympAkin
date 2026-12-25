# Research Backend Activation Policy

- **Default Patient Assessment Mode:** `LEGACY_BAYESIAN` (`ddxplus_bayesian_eig_v3`) ONLY.
- **All 7 Expanded Research Modes:** `RESEARCH_INTEGRATION_AVAILABLE_NOT_CLINICALLY_ACTIVATED` (score fusion strictly disabled; explicit `research_mode` required).
- **Quarantine Datasets:** Strictly excluded (`HTTP 422`).
