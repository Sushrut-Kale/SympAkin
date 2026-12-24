# Medical NER Training Report

| Run | Precision | Recall | Micro F1 | Relaxed F1 | Macro F1 | SYMPTOM F1 | DISEASE F1 | Peak VRAM | Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `distilbert_gold_s42` | 0.5331 | 0.5027 | 0.5174 | 0.6781 | 0.4009 | 0.462 | 0.6802 | 1575.58 MB | 212.92s |
| `distilbert_gold_weighted_s42` | 0.3364 | 0.6116 | 0.434 | 0.5878 | 0.3838 | 0.4688 | 0.6113 | 1583.5 MB | 213.81s |
| `biomedbert_gold_s42` | 0.6219 | 0.6024 | 0.612 | 0.7227 | 0.5005 | 0.5682 | 0.77 | 2741.69 MB | 352.03s |
| `biomedbert_gold_plus_weak_s42` | 0.6237 | 0.6038 | 0.6136 | 0.7278 | 0.5093 | 0.5754 | 0.7684 | 2755.3 MB | 457.15s |

- Selected model: **`biomedbert_gold_plus_weak_s42`** (`val micro_f1 = 0.6136`, `relaxed_f1 = 0.7278`).
- Per-label F1 on validation: `{"SYMPTOM": 0.5754, "CLINICAL_SIGN": 0.3131, "DISEASE": 0.7684, "MEDICATION": 0.5908, "ANATOMY": 0.6327, "CLINICAL_MEASUREMENT": 0.1058, "MEDICAL_PROCEDURE": 0.5792}`.
