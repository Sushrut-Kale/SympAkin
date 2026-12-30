# Resource Scheduling Report

- Bounded ONNX CPU threads (`intra=6, inter=1, ORT_SEQUENTIAL`).
- Voice worker bounded semaphore (`max_concurrency=2`) + HTTP `429` backpressure.
- Cooperative `/cancel` triggered automatically on client timeout + restart rate-limit (`3` restarts per `120s`).
- Idle Marathi TTS eviction (`marathi_idle_evict_seconds=300`) when unused.
