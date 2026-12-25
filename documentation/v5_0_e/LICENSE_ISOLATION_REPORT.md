# License Isolation Report

- `unverified_quarantine` requests rejected at API validation layer with `HTTP 422`.
- Under `license_profile="unrestricted"`, all `research_only` engines (`association_research_only_cohort_1`, `association_research_only_cohort_4`, `knowledge_graph_v5`) return `INELIGIBLE_LICENSE` cleanly across all 8 `ResearchMode`s (`sec['routing_matrix']`).
