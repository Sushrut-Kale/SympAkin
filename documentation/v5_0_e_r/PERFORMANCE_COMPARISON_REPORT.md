# Performance Comparison Report (V5.0-E vs V5.0-E-R)

| Metric | V5.0-E | V5.0-E-R | Notes |
|---|---|---|---|
| Cold Startup w/ CUDA Worker | `13602.87 ms` | `11515.15 ms` | Bounded ThreadPool pre-initialized |
| First-Turn NL `start-nl` | `1176.26 ms` | `696.41 ms` | Offline CUDA worker active |
| 50-Session Throughput | `37.75 sess/s` | `29.99 sess/s` | Comparable local load (`0` errors) |
