# Voice Worker Lifecycle & Recovery Report
- `VoiceWorkerClient` & `voice_worker_server.py` run on `127.0.0.1` over HTTP with `X-Worker-Token` (`hmac.compare_digest`), bounded concurrency (`BoundedSemaphore(2)`), crash auto-restart (`test_worker_and_failure_injection.py`), and parallel startup with NLP worker (`AssessmentService.__init__`, full dual-worker E2E cold boot ~`16.7–49.8s`).
