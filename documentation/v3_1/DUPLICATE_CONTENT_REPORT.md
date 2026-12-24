# EXACT FEATURE-VECTOR DUPLICATE & SYNTHETIC GENERATION AUDIT

Full `363`-token sparse evidence vector + `age` + `sex` SHA256 fingerprint audit across all `1,292,579` DDXPlus patients (mean active tokens per `validate` patient: **`18.61`**):

| Split | Total Rows | Unique Full Vectors | Identical Feature Vectors in `train_fit` | Identical Vector + Same Diagnosis | Exact Vector Overlap % |
| --- | --- | --- | --- | --- | --- |
| `train_fit` | `923,032` | `882,734` | `923,032` | `923,032` | `100.0%` |
| `calibration` | `102,570` | `101,985` | `7,894` | `7,894` | `7.7%` |
| `validate` | `132,448` | `131,840` | `7,767` | `7,767` | `5.86%` |
| `test` | `134,529` | `133,805` | `8,411` | `8,411` | `6.25%` |

**Scientific Conclusion:** `93.75%` of `ddxplus_test` (`126,118` of `134,529` patients) represent **unseen** symptom/demographic combinations absent from `train_fit`. Where collisions occur (`6.25%`), `100%` share the same diagnosis because high-incidence common syndromes (e.g., acute URI) with sparse symptom subsets collide naturally under DDXPlus's underlying Bayesian net.
