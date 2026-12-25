# Concurrency Qualification Report (1..50 Sessions)

`sqlite_integrity_after_concurrency = True`

| Concurrent Sessions | Wall Time | Throughput | p50 | p95 | p99 | Errors |
|---|---|---|---|---|---|---|
| 1 | `4.21 s` | `0.24 sess/s` | `4209.49 ms` | `4209.49 ms` | `4209.49 ms` | `0` |
| 5 | `0.191 s` | `26.14 sess/s` | `184.94 ms` | `187.11 ms` | `187.22 ms` | `0` |
| 10 | `0.375 s` | `26.66 sess/s` | `315.78 ms` | `361.26 ms` | `365.63 ms` | `0` |
| 20 | `0.682 s` | `29.32 sess/s` | `508.33 ms` | `584.32 ms` | `639.84 ms` | `0` |
| 50 | `1.667 s` | `29.99 sess/s` | `830.33 ms` | `1380.38 ms` | `1501.49 ms` | `0` |
