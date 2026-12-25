# Full-System Performance Report

- **Cold Startup With CUDA NLP Worker:** `13602.87 ms`
- **First-Turn Natural Language E2E (`start-nl`):** `1176.26 ms`
- **50-Session Parallel Throughput:** `37.75 sessions/sec` (`1.325s`, `0` errors)

| Endpoint | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| `nlp_extract_start` | `178.21` | `202.32` | `224.76` |
| `confirm_batch` | `11.96` | `21.15` | `21.49` |
| `multi_engine_reasoning` | `107.31` | `135.27` | `135.33` |
| `next_question` | `5.09` | `7.48` | `7.49` |
| `engine_explanations` | `99.62` | `109.78` | `111.74` |
| `research_summary` | `97.38` | `105.76` | `110.64` |
