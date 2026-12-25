# Complete Baseline Comparison
## DDXPlus
```json
{
  "dataset_prior_only": {
    "model": "dataset_prior_only",
    "n": 132448,
    "top1": 0.06535,
    "top3": 0.17973,
    "top5": 0.2367,
    "balanced_accuracy": 0.02041,
    "macro_precision": 0.00133,
    "macro_recall": 0.02041,
    "macro_f1": 0.0025,
    "macro_auroc_ovr": 0.5,
    "nll": 3.71648,
    "brier": 0.97201,
    "ece_15bins": 0.0025
  },
  "sparse_bernoulli_nb": {
    "model": "sparse_bernoulli_nb",
    "n": 132448,
    "top1": 0.99582,
    "top3": 1.0,
    "top5": 1.0,
    "balanced_accuracy": 0.99464,
    "macro_precision": 0.99615,
    "macro_recall": 0.99464,
    "macro_f1": 0.99508,
    "macro_auroc_ovr": 0.99996,
    "nll": 0.01066,
    "brier": 0.00637,
    "ece_15bins": 0.00035,
    "train_s": 1.68,
    "best_alpha": 0.5
  },
  "mixed_parent_gated_nb": {
    "model": "mixed_parent_gated_nb",
    "n": 132448,
    "top1": 0.99535,
    "top3": 1.0,
    "top5": 1.0,
    "balanced_accuracy": 0.99433,
    "macro_precision": 0.99516,
    "macro_recall": 0.99433,
    "macro_f1": 0.99466,
    "macro_auroc_ovr": 0.99996,
    "nll": 0.01161,
    "brier": 0.00705,
    "ece_15bins": 0.00093,
    "train_s": 0.62,
    "T": 0.87889
  },
  "hierarchical_shrunk_nb": {
    "model": "hierarchical_shrunk_nb",
    "n": 132448,
    "top1": 0.99582,
    "top3": 1.0,
    "top5": 1.0,
    "balanced_accuracy": 0.99464,
    "macro_precision": 0.99615,
    "macro_recall": 0.99464,
    "macro_f1": 0.99508,
    "macro_auroc_ovr": 0.99996,
    "nll": 0.01067,
    "brier": 0.00637,
    "ece_15bins": 0.00032,
    "train_s": 0.93,
    "T": 1.00321
  },
  "logistic_regression_120k": {
    "model": "logistic_regression_120k",
    "n": 132448,
    "top1": 0.99628,
    "top3": 1.0,
    "top5": 1.0,
    "balanced_accuracy": 0.99512,
    "macro_precision": 0.9965,
    "macro_recall": 0.99512,
    "macro_f1": 0.99554,
    "macro_auroc_ovr": 0.99996,
    "nll": 0.01097,
    "brier": 0.00602,
    "ece_15bins": 0.00058,
    "train_s": 37.37,
    "T": 0.79522,
    "train_rows": 119997
  },
  "lightgbm_40trees_120k": {
    "model": "lightgbm_40trees_120k",
    "n": 132448,
    "top1": 0.98553,
    "top3": 0.99002,
    "top5": 0.99003,
    "balanced_accuracy": 0.96484,
    "macro_precision": 0.97567,
    "macro_recall": 0.96484,
    "macro_f1": 0.96808,
    "macro_auroc_ovr": 0.97736,
    "nll": 0.29156,
    "brier": 0.02708,
    "ece_15bins": 0.01109,
    "train_s": 5.0,
    "T": 0.77483,
    "train_rows": 119997
  }
}
```
## NHAMCS
```json
{
  "dataset_prior_only": {
    "model": "nh_dataset_prior_only",
    "n": 3204,
    "top1": 0.8505,
    "top3": 0.89139,
    "top5": 0.9201,
    "balanced_accuracy": 0.07143,
    "macro_precision": 0.06075,
    "macro_recall": 0.07143,
    "macro_f1": 0.06566,
    "macro_auroc_ovr": 0.5,
    "nll": 0.7912,
    "brier": 0.27458,
    "ece_15bins": 0.00566,
    "bootstrap_ci": {
      "unique_patient_groups": 3204,
      "top1_mean": 0.8505,
      "top1_ci95": [
        0.8352,
        0.8639
      ]
    }
  },
  "nhamcs_bernoulli_nb": {
    "model": "nhamcs_bernoulli_nb",
    "n": 3204,
    "top1": 0.79089,
    "top3": 0.96192,
    "top5": 0.98939,
    "balanced_accuracy": 0.19404,
    "macro_precision": 0.34088,
    "macro_recall": 0.19404,
    "macro_f1": 0.19934,
    "macro_auroc_ovr": 0.89191,
    "nll": 0.70015,
    "brier": 0.31776,
    "ece_15bins": 0.02253,
    "bootstrap_ci": {
      "unique_patient_groups": 3204,
      "top1_mean": 0.7909,
      "top1_ci95": [
        0.7771,
        0.8034
      ]
    },
    "train_s": 0.004,
    "T": 1.37448
  },
  "nhamcs_logreg_unweighted": {
    "model": "nhamcs_logreg_unweighted",
    "n": 3204,
    "top1": 0.84519,
    "top3": 0.9666,
    "top5": 0.98783,
    "balanced_accuracy": 0.15091,
    "macro_precision": 0.35555,
    "macro_recall": 0.15091,
    "macro_f1": 0.18583,
    "macro_auroc_ovr": 0.90623,
    "nll": 0.53056,
    "brier": 0.23764,
    "ece_15bins": 0.03039,
    "bootstrap_ci": {
      "unique_patient_groups": 3204,
      "top1_mean": 0.8452,
      "top1_ci95": [
        0.8327,
        0.8583
      ]
    },
    "train_s": 1.199,
    "T": 1.01464
  },
  "nhamcs_logreg_balanced": {
    "model": "nhamcs_logreg_balanced",
    "n": 3204,
    "top1": 0.4226,
    "top3": 0.82584,
    "top5": 0.96816,
    "balanced_accuracy": 0.62627,
    "macro_precision": 0.19952,
    "macro_recall": 0.62627,
    "macro_f1": 0.24821,
    "macro_auroc_ovr": 0.89785,
    "nll": 1.79663,
    "brier": 0.80458,
    "ece_15bins": 0.22263,
    "bootstrap_ci": {
      "unique_patient_groups": 3204,
      "top1_mean": 0.4226,
      "top1_ci95": [
        0.4054,
        0.4398
      ]
    },
    "T": 1.31373
  },
  "nhamcs_lightgbm": {
    "model": "nhamcs_lightgbm",
    "n": 3204,
    "top1": 0.84488,
    "top3": 0.96754,
    "top5": 0.98814,
    "balanced_accuracy": 0.14515,
    "macro_precision": 0.27847,
    "macro_recall": 0.14515,
    "macro_f1": 0.17334,
    "macro_auroc_ovr": 0.90479,
    "nll": 0.53928,
    "brier": 0.24063,
    "ece_15bins": 0.02117,
    "bootstrap_ci": {
      "unique_patient_groups": 3204,
      "top1_mean": 0.8449,
      "top1_ci95": [
        0.8295,
        0.8577
      ]
    },
    "train_s": 0.315,
    "T": 1.03366
  }
}
```
