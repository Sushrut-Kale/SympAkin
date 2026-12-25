# Domain Confounding Audit (NHAMCS vs NAMCS)
```json
{
  "source_a": "nhamcs_ed",
  "source_b": "namcs_ambulatory",
  "shared_harmonized_features": 300,
  "validation_domain_prediction_auroc": 0.9984,
  "validation_domain_prediction_accuracy": 0.984,
  "unified_clinical_merging_blocked": true,
  "finding": "Severe source-setting confounding confirmed (AUROC=0.9984, acc=0.9840): harmonized symptom/vital features trivially separate NHAMCS acute ED visits from NAMCS ambulatory clinic visits, blocking blind concatenation."
}
```
