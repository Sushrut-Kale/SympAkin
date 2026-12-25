# Research Backend Activation Policy

- **Default Patient Assessment Mode:** `LEGACY_BAYESIAN` (`ddxplus_bayesian_eig_v3`) ONLY (`LEGACY_DEFAULT_ACTIVE`).
- **Expanded Reasoning Modes (`7` research modes):** Registered under `RESEARCH_INTEGRATION_AVAILABLE_NOT_CLINICALLY_ACTIVATED`. Never auto-activated without explicit `research_mode` request parameter.
- **Quarantined License Policy:** `unverified_quarantine` strictly rejected with HTTP `422`.
- **Release Hold:** Production/V6.0 integration remains HELD until `DEF_01` (`CONFIRM` immutability enforcement) is remediated and verified in V5.0-E-R / hotfix verification.
