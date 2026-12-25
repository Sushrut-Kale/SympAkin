# Association Patient Retrieval Benchmark (Development DDXPlus Validate, N=200)

> Warning: Evaluated strictly on previously exposed DDXPlus `validate` (`n=200`) for retrieval debugging. Scores are heuristic `ASSOCIATION_RELEVANCE_SCORE` values, NOT disease probabilities or clinical accuracy.

| Engine | Indexed Diseases | Pre-Bridge R@10 / Abst | Retrieval Rate | Recall@1 | Recall@5 | Recall@10 | Recall@20 | MRR | Mean ms |
|---|---|---|---|---|---|---|---|---|---|
| `association_unrestricted_cohort_1` | 158 | 0.0 / 1.0 | 1.0 | 0.865 | 0.995 | 1.0 | 1.0 | 0.925 | 2.8 |
| `association_unrestricted_cohort_4` | 4535 | 0.0 / 1.0 | 1.0 | 0.795 | 0.995 | 1.0 | 1.0 | 0.8888 | 5.14 |
| `association_research_only_cohort_1` | 200 | 0.0 / 1.0 | 1.0 | 0.735 | 0.92 | 0.985 | 1.0 | 0.8116 | 3.11 |
| `association_research_only_cohort_4` | 13079 | 0.0 / 1.0 | 1.0 | 0.725 | 0.93 | 0.985 | 1.0 | 0.8099 | 12.74 |
