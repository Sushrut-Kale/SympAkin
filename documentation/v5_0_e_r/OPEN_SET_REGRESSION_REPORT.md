# Open-Set 10-Category Regression & Abstention Limitations

Open-set probing across 10 stress categories (preserving untouched evaluation splits for future independent qualification):
- Explicit limitation preserved: clean abstention on unmapped/contradictory probe inputs does NOT prove universal clinical open-set detection.

| Category | V3 Abstained | Stopping Reason | Safety Status | All Non-Executed |
|---|---|---|---|---|
| `1_unsupported_disease_skin` | `True` | `LOW_CONFIDENCE_HIGH_ENTROPY` | `CLEAR` | `True` |
| `2_unrecognized_symptom` | `True` | `LOW_CONFIDENCE_HIGH_ENTROPY` | `UNSUPPORTED_PRESENTATION` | `True` |
| `3_contradictory_evidence` | `True` | `LOW_CONFIDENCE_HIGH_ENTROPY` | `CLEAR` | `True` |
| `4_insufficient_single_unknown` | `True` | `LOW_CONFIDENCE_HIGH_ENTROPY` | `CLEAR` | `True` |
| `5_nonmedical_input` | `True` | `LOW_CONFIDENCE_HIGH_ENTROPY` | `UNSUPPORTED_PRESENTATION` | `True` |
| `6_multiple_possible_conditions` | `False` | `None` | `CLEAR` | `False` |
| `7_missing_demographics` | `True` | `LOW_CONFIDENCE_HIGH_ENTROPY` | `CLEAR` | `True` |
| `8_incompatible_ed_setting` | `None` | `ED-scoped NHAMCS model blocked in explicit AMBULATORY setting (domain confounding AUROC=0.9984).` | `CLEAR` | `True` |
| `9_ambiguous_e53_assoc` | `None` | `NO_PROJECTED_CANONICAL_SYMPTOMS` | `CLEAR` | `True` |
| `10_corrupted_observation_value` | `True` | `UNSUPPORTED_OR_EMPTY_EVIDENCE` | `CLEAR` | `True` |
