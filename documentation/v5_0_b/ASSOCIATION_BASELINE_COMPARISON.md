# 10-Baseline Comparison (Cohort 0 & Cohort 1/4 Graph Consistency)
## Cohort 0 Graph Consistency (48 Indexed Diseases)
```json
{
  "random": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.1042,
    "top3": 0.1875,
    "top5": 0.2708,
    "top10": 0.4167,
    "top20": 0.7083,
    "mrr": 0.2049,
    "mrr_ci95": [
      0.1353,
      0.2775
    ],
    "ndcg_at_10": 0.2311,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.2708
  },
  "dataset_frequency": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.0833,
    "top3": 0.1458,
    "top5": 0.2083,
    "top10": 0.375,
    "top20": 0.7083,
    "mrr": 0.1783,
    "mrr_ci95": [
      0.1129,
      0.2592
    ],
    "ndcg_at_10": 0.1967,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.2083
  },
  "raw_overlap": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.875,
    "top3": 0.9792,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9278,
    "mrr_ci95": [
      0.8604,
      0.9775
    ],
    "ndcg_at_10": 0.9461,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "jaccard": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.875,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9306,
    "mrr_ci95": [
      0.8801,
      0.9792
    ],
    "ndcg_at_10": 0.9484,
    "abstention_rate": 0.1875,
    "selective_top5_accuracy": 1.0
  },
  "cosine": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.9167,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9583,
    "mrr_ci95": [
      0.9167,
      0.9896
    ],
    "ndcg_at_10": 0.9692,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "idf_weighted": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.875,
    "top3": 0.9792,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9278,
    "mrr_ci95": [
      0.8604,
      0.9775
    ],
    "ndcg_at_10": 0.9461,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "bm25": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.9167,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9583,
    "mrr_ci95": [
      0.9167,
      0.9896
    ],
    "ndcg_at_10": 0.9692,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "frequency_aware": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.875,
    "top3": 0.9792,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9278,
    "mrr_ci95": [
      0.8604,
      0.9775
    ],
    "ndcg_at_10": 0.9461,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "source_aware": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.875,
    "top3": 0.9792,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9278,
    "mrr_ci95": [
      0.8604,
      0.9775
    ],
    "ndcg_at_10": 0.9461,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "combined_conflict_aware": {
    "n": 48,
    "recall_retrieved": 1.0,
    "top1": 0.875,
    "top3": 0.9792,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9278,
    "mrr_ci95": [
      0.8604,
      0.9775
    ],
    "ndcg_at_10": 0.9461,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  }
}
```
## Cohort 0 DDXPlus Validate Bridge Probe
```json
{
  "validate_patients_sampled": 200,
  "locked_test_patients_used": 0,
  "cases_with_bridged_cohort0_symptom": 134,
  "bridged_ddx_eids": [
    "E_201",
    "E_66",
    "E_88",
    "E_91"
  ],
  "gap_explanation": "V5.0-A ingested DDXPlus KG relationships using 220 release_conditions French keys while patient_evidence stores E_* IDs; only CANONICAL_TO_DDXPLUS HPO anchors bridge without inventing unverified French-to-E_* rules."
}
```
## Cohort 1 Consistency
```json
{
  "random": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.18,
    "top3": 0.37,
    "top5": 0.45,
    "top10": 0.69,
    "top20": 0.92,
    "mrr": 0.3317,
    "mrr_ci95": [
      0.2674,
      0.3932
    ],
    "ndcg_at_10": 0.4011,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.45
  },
  "dataset_frequency": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.71,
    "top3": 0.93,
    "top5": 0.98,
    "top10": 0.98,
    "top20": 0.99,
    "mrr": 0.8194,
    "mrr_ci95": [
      0.7587,
      0.8745
    ],
    "ndcg_at_10": 0.859,
    "abstention_rate": 0.71,
    "selective_top5_accuracy": 0.931
  },
  "raw_overlap": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.99,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9933,
    "mrr_ci95": [
      0.98,
      1.0
    ],
    "ndcg_at_10": 0.995,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "jaccard": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.86,
    "top3": 0.97,
    "top5": 0.98,
    "top10": 0.99,
    "top20": 1.0,
    "mrr": 0.9131,
    "mrr_ci95": [
      0.8664,
      0.9583
    ],
    "ndcg_at_10": 0.932,
    "abstention_rate": 0.45,
    "selective_top5_accuracy": 0.9818
  },
  "cosine": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.96,
    "top3": 0.99,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.977,
    "mrr_ci95": [
      0.9499,
      1.0
    ],
    "ndcg_at_10": 0.9828,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "idf_weighted": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.99,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9933,
    "mrr_ci95": [
      0.98,
      1.0
    ],
    "ndcg_at_10": 0.995,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "bm25": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.97,
    "top3": 0.99,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9825,
    "mrr_ci95": [
      0.96,
      1.0
    ],
    "ndcg_at_10": 0.9869,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "frequency_aware": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 1.0,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 1.0,
    "mrr_ci95": [
      1.0,
      1.0
    ],
    "ndcg_at_10": 1.0,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "source_aware": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.99,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9933,
    "mrr_ci95": [
      0.98,
      1.0
    ],
    "ndcg_at_10": 0.995,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  },
  "combined_conflict_aware": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 1.0,
    "top3": 1.0,
    "top5": 1.0,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 1.0,
    "mrr_ci95": [
      1.0,
      1.0
    ],
    "ndcg_at_10": 1.0,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 1.0
  }
}
```
