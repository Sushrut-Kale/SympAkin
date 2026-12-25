# Medical Evidence Projection Evaluation

Tested multi-engine projection across 11 mixed canonical observations (`PRESENT`, `ABSENT`, `UNKNOWN`, `UNCERTAIN`, `HISTORICAL`, `FAMILY`, `AMBIGUOUS` `E_53`, `PARTIAL_MAPPING` `E_7`, HPO terms, and `CLINICAL:PAIN_SCORE`).

| Engine | Supported | Unsupported/Rejected | Ambiguous Caught | Partial Caught | Explicit Negatives Preserved | Unsafe Leak |
|---|---|---|---|---|---|---|
| `ddxplus_bayesian_eig_v3` | 7 | 4 | 1 | 2 | 1 | `False` |
| `ddxplus_mixed_parent_nb_v5c` | 6 | 5 | 1 | 2 | 1 | `False` |
| `association_research_only_cohort_4` | 5 | 6 | 1 | 3 | 1 | `False` |
| `nhamcs_ed_logreg_v5c` | 1 | 10 | 0 | 0 | 1 | `False` |
| `phenopacket_conditional_phenotype_v5c` | 5 | 6 | 0 | 0 | 1 | `False` |
