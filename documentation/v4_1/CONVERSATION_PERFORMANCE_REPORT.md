# Performance Optimization & Latency Report
- Fast command pre-routing (`fast_confirm_all_turn=17.3 ms`, `fast_interruption_turn=13.9 ms`) vs full medical extraction turn (`319.69 ms`).
- Concurrency: 1-conc p95 `281.92 ms`, 5-conc `591.94 ms`, 10-conc `596.17 ms`, 20-conc `1418.64 ms` (`QPS=13.14`).
