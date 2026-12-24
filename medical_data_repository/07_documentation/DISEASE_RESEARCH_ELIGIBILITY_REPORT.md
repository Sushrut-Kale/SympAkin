# DISEASE RESEARCH ELIGIBILITY REPORT (TASK 7)

Generated: `2026-12-24T13:10:29Z`

Output File: `05_integrated/research_ready_core/disease_research_eligibility.parquet` (`153,348` unique diseases across permitted `unrestricted` and `research_only` tiers).

> [!NOTE]
> Research tiers reflect **data availability only**, NOT clinical validation or autonomous diagnostic readiness.

## 1. Eligibility Tier Distribution

| Tier | Disease Count | Documented Criteria |
| --- | --- | --- |
| TIER A | 5,281 | Controlled probabilistic inference experiments (>=3 conditional P(symptom|disease) values and >=3 distinct associated symptoms from >=1 verified research/unrestricted source). |
| TIER B | 13,652 | Association-based symptom matching experiments (not Tier A; >=3 distinct associated symptoms or >=3 frequency-band annotations). |
| TIER C | 132,316 | Knowledge graph & terminology research only (1-2 symptom relations, risk factors, prevalence, triage link, or resolved standard ontology term without >=3 symptoms). |
| TIER D | 2,099 | Insufficient or unresolved evidence (0 symptom relations and unresolved disease entity or isolated label). |
