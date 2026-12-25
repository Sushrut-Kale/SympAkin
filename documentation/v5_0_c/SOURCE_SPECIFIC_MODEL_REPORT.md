# Source-Specific Models (NHAMCS ED & NAMCS Ambulatory)
## NHAMCS Frequent ED 14-Class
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
## NHAMCS Binary One-vs-Rest (COVID-19 U071, Alcohol Abuse F101)
```json
{
  "ICD10CM:U071": {
    "val_positives": 87,
    "val_total": 3204,
    "auroc": 0.9182,
    "pr_auc": 0.3346
  },
  "ICD10:F101": {
    "val_positives": 23,
    "val_total": 3204,
    "auroc": 0.963,
    "pr_auc": 0.4008
  }
}
```
## NAMCS Frequent Ambulatory 4-Class
```json
{
  "namcs_bernoulli_nb": {
    "model": "namcs_bernoulli_nb",
    "n": 1663,
    "top1": 0.93025,
    "top3": 0.99699,
    "top5": 1.0,
    "balanced_accuracy": 0.33763,
    "macro_precision": 0.37311,
    "macro_recall": 0.33763,
    "macro_f1": 0.34769,
    "macro_auroc_ovr": 0.84217,
    "nll": 0.23905,
    "brier": 0.11084,
    "ece_15bins": 0.01355,
    "bootstrap_ci": {
      "unique_patient_groups": 1663,
      "top1_mean": 0.9302,
      "top1_ci95": [
        0.9176,
        0.9399
      ]
    }
  },
  "namcs_logreg": {
    "model": "namcs_logreg",
    "n": 1663,
    "top1": 0.93506,
    "top3": 0.99639,
    "top5": 1.0,
    "balanced_accuracy": 0.34449,
    "macro_precision": 0.61538,
    "macro_recall": 0.34449,
    "macro_f1": 0.3756,
    "macro_auroc_ovr": 0.8852,
    "nll": 0.20257,
    "brier": 0.09721,
    "ece_15bins": 0.02195,
    "bootstrap_ci": {
      "unique_patient_groups": 1663,
      "top1_mean": 0.9351,
      "top1_ci95": [
        0.9218,
        0.9459
      ]
    }
  }
}
```
