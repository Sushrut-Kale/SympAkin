# PERFORMANCE BENCHMARK REPORT (PHASE 11)

Measured directly on host (`28` logical CPUs, `16.87 GB` RAM) via `scripts/run_performance_load_benchmark.py` (`300` sequential requests + `20` concurrent starts):

| Metric | Measured Value |
| --- | --- |
| Cold-start lifespan init | `41.52 ms` |
| Warm `/health/ready` latency | `9.81 ms` |
| Mean latency | `7.46 ms` |
| P50 latency | `8.19 ms` |
| P95 latency | `9.55 ms` |
| P99 latency | `10.22 ms` |
| Sequential throughput | `133.95 req/s` |
| Concurrent starts (20 req, 8 workers) | `20/20` `200 OK` in `228.18 ms` |
| Peak process RSS memory | `69.93 MB` |
