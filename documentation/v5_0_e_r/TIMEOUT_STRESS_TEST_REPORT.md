# Controlled 100-Run & Concurrent Burst Timeout Benchmark

- **Configured Deadline / Task Duration:** `50 ms` deadline vs `350 ms` injected work (`100` sequential repeats + 12-caller burst).
- **Timed-Out Engine Status Count:** `100 / 100` (`V3` preserved `100/100`).
- **Caller Latency Distribution:** `p50=61.25 ms`, **`p95=65.99 ms`** (`<= 100 ms` target: `True`), `p99=66.57 ms`, `max=66.75 ms` (`no_caller_waited_350ms=True`).
- **12-Caller Concurrent Burst:** `p95=91.86 ms`, `max=93.05 ms`.
- **Resource & Worker Bounds:** `threads_before=5`, `threads_after_drain=5`, `inflight_after_drain=0`, `unbounded_worker_growth=0`.
