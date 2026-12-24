# Hybrid NER Regression Investigation (Development Data n=890)
| Strategy | Micro F1 | Relaxed F1 | SYMPTOM F1 | DISEASE F1 |
|---|---:|---:|---:|---:|
| `1_standalone_biomedbert` | 0.6135 | 0.7278 | 0.5754 | 0.7684 |
| `2_v4_0_b_rules` | 0.1173 | 0.1459 | 0.0348 | 0.2763 |
| `3_frozen_v4_0_d_hybrid` | 0.5863 | 0.6912 | 0.3319 | 0.7281 |
| `4_dev_transformer_first` | 0.6135 | 0.7278 | 0.5754 | 0.7684 |
| `5_dev_rules_first_union` | 0.3564 | 0.4324 | 0.0468 | 0.5641 |
| `6_dev_confidence_union` | 0.6122 | 0.7262 | 0.5734 | 0.7678 |
| `7_dev_conflict_aware_arbitration` | 0.6135 | 0.7278 | 0.5754 | 0.7684 |

- **Root Causes:** `56` valid BiomedBERT SYMPTOM spans suppressed by `_is_valid_transformer_span`, plus additive `ddxplus_curated_alias` / `curated_core` spans on short MedMentions texts + partial-overlap suppression in `run_hybrid_ner`. Both `4_dev_transformer_first` and `7_dev_conflict_aware_arbitration` recover full `0.6135` Micro F1 / `0.5754` SYMPTOM F1.
