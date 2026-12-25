# Ablation Study (Cohort 0 & Cohort 4)
## Cohort 0 Graph Consistency Ablations
```json
{
  "full_model": {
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
  "no_idf": {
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
  "no_frequency": {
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
  "no_source_quality": {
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
  "no_negative_evidence": {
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
  "no_conflict_penalty": {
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
  "no_coverage_bonus": {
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
## Cohort 4 Graph Consistency Ablations
```json
{
  "full_model": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.64,
    "top3": 0.83,
    "top5": 0.85,
    "top10": 0.91,
    "top20": 0.96,
    "mrr": 0.7412,
    "mrr_ci95": [
      0.681,
      0.8113
    ],
    "ndcg_at_10": 0.7788,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.85
  },
  "no_idf": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.65,
    "top3": 0.81,
    "top5": 0.86,
    "top10": 0.89,
    "top20": 0.95,
    "mrr": 0.7432,
    "mrr_ci95": [
      0.6825,
      0.8151
    ],
    "ndcg_at_10": 0.7755,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.86
  },
  "no_frequency": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.84,
    "top3": 0.96,
    "top5": 0.98,
    "top10": 1.0,
    "top20": 1.0,
    "mrr": 0.9045,
    "mrr_ci95": [
      0.8595,
      0.9459
    ],
    "ndcg_at_10": 0.9284,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.98
  },
  "no_source_quality": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.64,
    "top3": 0.89,
    "top5": 0.91,
    "top10": 0.97,
    "top20": 0.99,
    "mrr": 0.7665,
    "mrr_ci95": [
      0.712,
      0.8308
    ],
    "ndcg_at_10": 0.8154,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.91
  },
  "no_negative_evidence": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.64,
    "top3": 0.83,
    "top5": 0.85,
    "top10": 0.91,
    "top20": 0.96,
    "mrr": 0.7412,
    "mrr_ci95": [
      0.681,
      0.8113
    ],
    "ndcg_at_10": 0.7788,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.85
  },
  "no_conflict_penalty": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.64,
    "top3": 0.83,
    "top5": 0.85,
    "top10": 0.91,
    "top20": 0.96,
    "mrr": 0.7412,
    "mrr_ci95": [
      0.681,
      0.8113
    ],
    "ndcg_at_10": 0.7788,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.85
  },
  "no_coverage_bonus": {
    "n": 100,
    "recall_retrieved": 1.0,
    "top1": 0.6,
    "top3": 0.76,
    "top5": 0.79,
    "top10": 0.83,
    "top20": 0.87,
    "mrr": 0.688,
    "mrr_ci95": [
      0.6161,
      0.7698
    ],
    "ndcg_at_10": 0.7181,
    "abstention_rate": 0.0,
    "selective_top5_accuracy": 0.79
  }
}
```
