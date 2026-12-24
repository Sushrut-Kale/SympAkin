# PERFORMANCE & RESOURCE CONSUMPTION REPORT (V4.0-B)

Hardware: `Windows 11`, `Python 3.13.13`, `15.71 GiB RAM`, `Intel64 20 physical / 28 logical cores`, offline single-process benchmark:

| Metric | Measured Result | Target Comparison |
| --- | --- | --- |
| Cold Initialization (Aho-Corasick Index Build) | **`3432.51 ms`** (`3.43 s`) | One-time startup build |
| Warm Initialization (Cached) | **`1.39 ms`** | Instantaneous reuse |
| Short-Text P50 / P95 / P99 Latency (`n=200`) | **`0.962 ms` / `1.838 ms` / `2.131 ms`** | Well below `< 250 ms` target! |
| Short-Text Throughput | **`944.19 req/s`** | Local single-thread |
| Long-Text P95 Latency (`~1 KB` clinical paragraph) | **`26.267 ms`** | Well below `< 250 ms` |
| Peak Process RSS Memory | **`972.32 MB`** (`nlp/` workspace `368.42 MB`) | Bounded under `1 GB` |
| Concurrent Queries (`8` workers x `100` runs) | **`100 / 100`** clean completions | Thread-safe |
