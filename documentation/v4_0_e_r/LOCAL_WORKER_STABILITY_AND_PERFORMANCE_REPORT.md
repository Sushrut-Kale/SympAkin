# Worker Reliability, Concurrency & Latency
- Raised `startup_timeout_s` to `240.0`s + implemented `_terminate_proc_tree()` using `psutil` in `nlp/worker/worker_client.py`.
- Concurrency benchmark (`start-nl -> CONFIRM_ALL -> answer-nl`):
  - 1 thread: p95 `1962.54 ms`, QPS `0.51`
  - 5 threads: p95 `2646.13 ms`, QPS `1.86`
  - 10 threads: p95 `1964.73 ms`, QPS `5.02`
  - 20 threads: p95 `3210.87 ms`, QPS `6.02`
