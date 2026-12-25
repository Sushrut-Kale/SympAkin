# Calibration Comparison (Uncalibrated vs Temperature vs PAVA Isotonic)
```json
{
  "sparse_bernoulli_nb": {
    "optimal_temperature": 1.0093,
    "methods": {
      "uncalibrated": {
        "top1": 0.99582,
        "nll": 0.01067,
        "brier": 0.00637,
        "ece_15bins": 0.00035
      },
      "temperature_scaled": {
        "top1": 0.99582,
        "nll": 0.01066,
        "brier": 0.00637,
        "ece_15bins": 0.00035
      },
      "isotonic_top1_adjusted": {
        "top1": 0.99576,
        "nll": 0.01126,
        "brier": 0.00643,
        "ece_15bins": 0.00051
      }
    }
  },
  "mixed_parent_gated_nb": {
    "optimal_temperature": 0.87889,
    "methods": {
      "uncalibrated": {
        "top1": 0.99535,
        "nll": 0.01165,
        "brier": 0.00709,
        "ece_15bins": 0.00109
      },
      "temperature_scaled": {
        "top1": 0.99535,
        "nll": 0.01161,
        "brier": 0.00705,
        "ece_15bins": 0.00093
      },
      "isotonic_top1_adjusted": {
        "top1": 0.99534,
        "nll": 0.01209,
        "brier": 0.00702,
        "ece_15bins": 0.00055
      }
    }
  },
  "hierarchical_shrunk_nb": {
    "optimal_temperature": 1.00321,
    "methods": {
      "uncalibrated": {
        "top1": 0.99582,
        "nll": 0.01067,
        "brier": 0.00637,
        "ece_15bins": 0.00032
      },
      "temperature_scaled": {
        "top1": 0.99582,
        "nll": 0.01067,
        "brier": 0.00637,
        "ece_15bins": 0.00032
      },
      "isotonic_top1_adjusted": {
        "top1": 0.99579,
        "nll": 0.01108,
        "brier": 0.00641,
        "ece_15bins": 0.00049
      }
    }
  },
  "logreg_120k": {
    "optimal_temperature": 0.79522,
    "methods": {
      "uncalibrated": {
        "top1": 0.99628,
        "nll": 0.01156,
        "brier": 0.00605,
        "ece_15bins": 0.00145
      },
      "temperature_scaled": {
        "top1": 0.99628,
        "nll": 0.01097,
        "brier": 0.00602,
        "ece_15bins": 0.00058
      },
      "isotonic_top1_adjusted": {
        "top1": 0.99628,
        "nll": 0.01133,
        "brier": 0.00606,
        "ece_15bins": 0.00074
      }
    }
  },
  "lightgbm_120k": {
    "optimal_temperature": 0.77483,
    "methods": {
      "uncalibrated": {
        "top1": 0.98553,
        "nll": 0.29383,
        "brier": 0.02708,
        "ece_15bins": 0.00844
      },
      "temperature_scaled": {
        "top1": 0.98553,
        "nll": 0.29156,
        "brier": 0.02708,
        "ece_15bins": 0.01109
      },
      "isotonic_top1_adjusted": {
        "top1": 0.98553,
        "nll": 0.30034,
        "brier": 0.02718,
        "ece_15bins": 0.00077
      }
    }
  }
}
```
## NHAMCS Calibration
```json
{
  "nb": {
    "optimal_temperature": 1.37448,
    "methods": {
      "uncalibrated": {
        "top1": 0.79089,
        "nll": 0.7637,
        "brier": 0.32682,
        "ece_15bins": 0.08787
      },
      "temperature_scaled": {
        "top1": 0.79089,
        "nll": 0.70015,
        "brier": 0.31776,
        "ece_15bins": 0.02253
      },
      "isotonic_top1_adjusted": {
        "top1": 0.78589,
        "nll": 0.72294,
        "brier": 0.31884,
        "ece_15bins": 0.01906
      }
    }
  },
  "logreg": {
    "optimal_temperature": 1.01464,
    "methods": {
      "uncalibrated": {
        "top1": 0.84519,
        "nll": 0.53089,
        "brier": 0.23794,
        "ece_15bins": 0.03061
      },
      "temperature_scaled": {
        "top1": 0.84519,
        "nll": 0.53056,
        "brier": 0.23764,
        "ece_15bins": 0.03039
      },
      "isotonic_top1_adjusted": {
        "top1": 0.84176,
        "nll": 0.53557,
        "brier": 0.23883,
        "ece_15bins": 0.02508
      }
    }
  },
  "logreg_balanced": {
    "optimal_temperature": 1.31373,
    "methods": {
      "uncalibrated": {
        "top1": 0.4226,
        "nll": 1.85024,
        "brier": 0.82457,
        "ece_15bins": 0.21921
      },
      "temperature_scaled": {
        "top1": 0.4226,
        "nll": 1.79663,
        "brier": 0.80458,
        "ece_15bins": 0.22263
      },
      "isotonic_top1_adjusted": {
        "top1": 0.42072,
        "nll": 1.61018,
        "brier": 0.72991,
        "ece_15bins": 0.01814
      }
    }
  },
  "lightgbm": {
    "optimal_temperature": 1.03366,
    "methods": {
      "uncalibrated": {
        "top1": 0.84488,
        "nll": 0.54064,
        "brier": 0.2412,
        "ece_15bins": 0.0245
      },
      "temperature_scaled": {
        "top1": 0.84488,
        "nll": 0.53928,
        "brier": 0.24063,
        "ece_15bins": 0.02117
      },
      "isotonic_top1_adjusted": {
        "top1": 0.84426,
        "nll": 0.55478,
        "brier": 0.24273,
        "ece_15bins": 0.00803
      }
    }
  }
}
```
