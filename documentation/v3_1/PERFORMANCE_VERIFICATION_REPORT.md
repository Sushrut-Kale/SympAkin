# PERFORMANCE & CONCURRENCY VERIFICATION REPORT

Benchmark Workload: **`20` concurrent multi-turn sessions** (`8` worker threads, `160` total HTTP requests via FastAPI ASGI TestClient + SQLite WAL + DuckDB KG enabled).

- **Cold App Startup:** **`15.88 ms`**
- **Total Wall Time / Throughput:** `3.379 s` -> **`47.35 req/s`**, `0` failures
- **Process Memory (RSS):** `110.0 MB` -> **`159.06 MB`** (strictly bounded; zero 64.45 GiB bulk RAM loading)
- **Latency Breakdown:**

| Endpoint | Count | P50 (ms) | P95 (ms) | P99 (ms) |
| --- | --- | --- | --- | --- |
| `POST /start` | `20` | `38.354` | `165.168` | `197.735` |
| `POST /answer` | `80` | `33.398` | `73.616` | `98.415` |
| `GET /differential` | `20` | `555.678` | `1911.251` | `1943.551` |
| `GET /explanation` | `20` | `23.128` | `51.312` | `73.12` |
| `POST /finish` | `20` | `14.806` | `49.546` | `67.182` |

**V3.0 vs V3.1 Reconciliation:** V3.0's `9.55 ms` P95 measured warm single-thread `/answer` steps (`include_kg_context=False`), whereas V3.1 measured concurrent 8-thread sessions with cold `include_kg_context=True`. Cold uncached DuckDB `/differential` Parquet joins (`p50=555.678ms`, `p95=1911.251ms`) are an explicit optimization target for future releases (e.g., startup pre-warm or DuckDB indexed cache).
