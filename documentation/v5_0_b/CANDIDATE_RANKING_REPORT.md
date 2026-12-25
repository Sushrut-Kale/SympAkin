# Candidate Ranking Report (10 Baselines)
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
