# V5.0-A Data Quality Validation Report
All automated checks passed (`True`):
```json
{
  "unique_canonical_disease_ids": {
    "passed": true,
    "count": 151849
  },
  "unique_canonical_symptom_ids": {
    "passed": true,
    "count": 26370
  },
  "relationship_disease_ref_integrity": {
    "passed": true,
    "orphan_count": 0
  },
  "relationship_symptom_ref_integrity": {
    "passed": true,
    "orphan_count": 0
  },
  "non_disease_targets_excluded": {
    "passed": true,
    "leaks": 0
  },
  "valid_relationship_semantics": {
    "passed": true,
    "unexpected": []
  },
  "valid_probability_and_bound_ranges": {
    "passed": true,
    "out_of_range": 0
  },
  "quarantine_and_license_isolation": {
    "passed": true,
    "quarantine_leaks": 0,
    "research_leaks_in_unrestricted": 0
  },
  "cohort_0_baseline_49": {
    "passed": true,
    "count": 49
  },
  "patient_split_unique_ids": {
    "passed": true,
    "count": 44889
  }
}
```
