# FINAL SYSTEM STATUS REPORT (SYMPAKIN V3.1)

**Overall Classification:** **`V3.1 RESEARCH BACKEND VERIFIED WITH DOCUMENTED LIMITATIONS`**  
**Ready for V4.0 Local NLP Integration:** **`YES`** (Clinical validation remains externally blocked pending clinician sign-off).

| Dimension | Verified V3.1 Result |
| --- | --- |
| Frozen Manifest Checksums | **`67 / 67`** SHA256 verified (`0` missing, `0` mismatches) |
| Split & ID Leakage Overlaps | **`0`** across `train_fit` (`923,032`), `calibration` (`102,570`), `validate` (`132,448`), `test` (`134,529`) |
| Exact Feature Collision (`validate` / `test`) | **`5.86%` / `6.25%`** (`93.75%` of `test` unseen) |
| `validate` Adaptive (`B=20`, `n=2,000`) | Top-1 **`0.9745`**, Top-3 **`0.9955`**, ECE **`0.007874`**, Mean Qs **`5.484`** |
| Preserved `ddxplus_test` Full-Info (`n=134,529`) | Top-1 **`0.99602`** (read-only preserved from V3.0; untouched by V3.1 tuning) |
| API-vs-Offline Math Parity (`n=20`) | **`20/20`** exact sequence & top-1 match (max diff `4.6e-07`) |
| Concurrent Benchmark (`20` sessions, `8` threads) | `160` requests, `0` errors, `47.35 RPS`, `/answer` p95 `73.616ms`, `/differential` cold p95 `1911.251ms`, RSS `159.06MB` |
| Strict Offline Network Independence | **`0`** outbound calls (`0` forbidden SDKs; `96` packages locked) |
| Automated Tests & Line Coverage | **`44 passed / 0 failed / 0 skipped`** (`24` V3/V3.1 + `20` V2 dataset); **`91.12%`** coverage |
