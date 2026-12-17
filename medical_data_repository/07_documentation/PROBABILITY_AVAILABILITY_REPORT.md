# Probability Availability & Semantics Audit

No graph weights, TF-IDF scores, severity weights, or synthetic record counts were converted into clinical probabilities.

| Tier & Probability Type | Row Count | Numeric `P(S|D)` Populated |
|---|---:|---:|
| `research_only::CONSENSUS_LIKELIHOOD_CATEGORY` | 10,352 | 0 |
| `research_only::DATASET_RECORD_FREQUENCY_NOT_POPULATION_PROBABILITY` | 522 | 0 |
| `research_only::EMPIRICAL_CASE_SERIES_RATIO` | 107,178 | 107,178 |
| `research_only::GRAPH_EDGE_BINARY` | 306,377 | 0 |
| `research_only::HPO_FREQUENCY_TERM` | 182,774 | 0 |
| `research_only::KG_EDGE_CURATED` | 268,735 | 0 |
| `research_only::LITERATURE_COOCCURRENCE_TFIDF` | 10,465 | 0 |
| `unrestricted::FREQUENCY_BAND` | 116,917 | 0 |
| `unrestricted::NONE` | 888 | 0 |
| `unverified_quarantine::P_SYMPTOM_GIVEN_DISEASE` | 584 | 584 |
| `unverified_quarantine::SYNTHETIC_OR_KAGGLE_SAMPLE_PROPORTION` | 5,256 | 0 |
| `unverified_quarantine::UNVERIFIED_BINARY_LIST` | 321 | 0 |
| `unverified_quarantine::UNVERIFIED_BINARY_MATRIX` | 967 | 0 |