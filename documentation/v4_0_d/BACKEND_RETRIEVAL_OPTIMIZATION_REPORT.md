# Backend DuckDB Retrieval Optimization Report
- Warm-up once (`2.016s`) materializing non-patient immutable Parquet tables into thread-safe `:memory:` DuckDB.
- 10-thread concurrent benchmark (`profile_parity_equal = True`): V3.1 uncached P95 `820.86 ms` (wall `825.72 ms`) -> V4.0-D cached P95 **`105.25 ms`** (wall `123.88 ms`).
