# PERFORMANCE & CONCURRENCY VERIFICATION REPORT

Benchmark Workload: **`20` concurrent multi-turn sessions** (`8` worker threads, `160` total HTTP requests via FastAPI ASGI TestClient + SQLite WAL + DuckDB KG enabled).

- **Cold App Startup:** **`16.86 ms`**
- **Total Wall Time / Throughput:** `3.62 s` -> **`44.2 req/s`**, `0` failures
- **Process Memory (RSS):** `110.56 MB` -> **`160.48 MB`** (strictly bounded; zero 64.45 GiB bulk RAM loading)
- **Latency Breakdown:**

| Endpoint | Count | P50 (ms) | P95 (ms) | P99 (ms) |
| --- | --- | --- | --- | --- |
| `POST /start` | `20` | `72.054` | `250.56` | `353.184` |
| `POST /answer` | `80` | `43.338` | `123.815` | `141.534` |
| `GET /differential` | `20` | `499.813` | `2015.9` | `2188.888` |
| `GET /explanation` | `20` | `25.77` | `69.156` | `69.867` |
| `POST /finish` | `20` | `16.729` | `65.257` | `74.426` |

**V3.0 vs V3.1 Reconciliation:** V3.0's `9.55 ms` P95 measured warm single-thread `/answer` steps (`include_kg_context=False`), whereas V3.1 measured concurrent 8-thread sessions with cold `include_kg_context=True`. Cold uncached DuckDB `/differential` Parquet joins (`p50=499.813ms`, `p95=2015.9ms`) are an explicit optimization target for future releases (e.g., startup pre-warm or DuckDB indexed cache).
