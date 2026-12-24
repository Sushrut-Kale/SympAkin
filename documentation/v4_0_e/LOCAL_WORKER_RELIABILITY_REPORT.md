# Local Loopback Worker Reliability Report
- Startup: `9.39s` on `cuda`.
- Verified `401` on invalid/missing `X-Worker-Token`, `PermissionError` blocking research inference under `unrestricted` worker, bounded semaphore concurrency, clean `DEGRADED` fallback when unreachable, and graceful `/shutdown` cleanup.
