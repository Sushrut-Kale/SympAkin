# Statistical Reporting Erratum (Recomputed Offline From `ner_evaluation_predictions.jsonl`)
- **Cause:** `STATISTICAL_SIGNIFICANCE_REPORT.md` paired per-document mean F1 bootstrap 95% CIs (`[0.4758, 0.5152]` Hybrid, `[0.5007, 0.5403]` BiomedBERT) next to corpus micro-F1 point estimates (`0.5659`, `0.5981`).
- **Exact Reconciled Values (`n=745`, 1,000 resamples, seed=42, ZERO new eval inference):**
  - `V4.0-C BiomedBERT`: Corpus Micro-F1 `0.598` CI `[0.5825, 0.6138]` | Doc Mean F1 (empty=0) `0.5208` CI `[0.5007, 0.5403]`
  - `V4.0-D Frozen Hybrid`: Corpus Micro-F1 `0.5659` CI `[0.5491, 0.5816]` | Doc Mean F1 (empty=0) `0.4957` CI `[0.4757, 0.5151]`
