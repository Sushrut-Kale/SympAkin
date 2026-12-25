# Bounded Concurrency & Optimistic Locking Verification

_Generated UTC: 2026-12-25T16:32:26.266970+00:00_

{
  "concurrency_1": {
    "requests_sessions": 1,
    "errors": 0,
    "error_details": [],
    "wall_seconds": 0.073,
    "throughput_sessions_per_sec": 13.72,
    "latency_p50_ms": 71.94,
    "latency_p95_ms": 71.94,
    "latency_max_ms": 71.94
  },
  "concurrency_5": {
    "requests_sessions": 5,
    "errors": 0,
    "error_details": [],
    "wall_seconds": 0.098,
    "throughput_sessions_per_sec": 51.24,
    "latency_p50_ms": 66.96,
    "latency_p95_ms": 87.96,
    "latency_max_ms": 92.55
  },
  "concurrency_10": {
    "requests_sessions": 10,
    "errors": 0,
    "error_details": [],
    "wall_seconds": 0.226,
    "throughput_sessions_per_sec": 44.29,
    "latency_p50_ms": 111.42,
    "latency_p95_ms": 205.38,
    "latency_max_ms": 220.96
  },
  "concurrency_20": {
    "requests_sessions": 20,
    "errors": 0,
    "error_details": [],
    "wall_seconds": 0.722,
    "throughput_sessions_per_sec": 27.68,
    "latency_p50_ms": 208.48,
    "latency_p95_ms": 603.55,
    "latency_max_ms": 716.27
  },
  "concurrency_50": {
    "requests_sessions": 50,
    "errors": 0,
    "error_details": [],
    "wall_seconds": 1.52,
    "throughput_sessions_per_sec": 32.89,
    "latency_p50_ms": 195.0,
    "latency_p95_ms": 1226.97,
    "latency_max_ms": 1499.97
  },
  "revision_lock_conflict_check": {
    "first_update_status": 200,
    "stale_revision_status": 409,
    "conflict_blocked_409": true
  }
}
