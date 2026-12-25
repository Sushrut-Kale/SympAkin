# Timeout Enforcement Root Cause (`DEF_02`)

- Pre-fix `backend/app/reasoning/reasoning_coordinator.py` wrapped every orchestration in `with ThreadPoolExecutor(...) as pool:`. When a secondary engine exceeded the configured timeout, `Future.result(timeout=...)` caught `FuturesTimeoutError`, but exiting the `with` block called `pool.shutdown(wait=True)`, stalling the caller for the entire `350ms+` background task duration (`repro=3181.15 ms`).
