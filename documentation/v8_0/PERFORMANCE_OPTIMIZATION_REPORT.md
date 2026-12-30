# Performance Optimization Report

- NLP+reasoning 100 turns: **`p50=73.4 ms`**, **`p95=103.9 ms`**, **`p99=154.16 ms`**.
- Kokoro CPU threads `6→8` (inherited V7.1 optimization; EN chunk-0 streaming TTFA `898.4 ms`).
- Bol Marathi Q8 fixed (`ref_s`), **`10.89%`** faster & **`13.0%`** smaller vs FP32 (`2616.91 ms` vs `2936.62 ms`).
