# API & Security Regression Report

- **Streaming Oversized Payload Without Content-Length (`CS54` & `test_streaming_chunked_oversize_and_hmac_tamper`):** rejected **HTTP `413`** mid-stream without unbounded memory buffering (`backend/app/main.py`).
- **Discriminated Strict Confirmation & Schema Enforcement:** extra/unexpected/override fields rejected **HTTP `422`** across API and service layers.
- **Full Security Matrix:** `55/55` cases passed cleanly (`0` unauthorized mutations).
