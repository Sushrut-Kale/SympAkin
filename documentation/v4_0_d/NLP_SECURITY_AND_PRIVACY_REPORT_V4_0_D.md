# Security & Privacy Audit (V4.0-D)
- Loopback `127.0.0.1` worker authenticated via `X-Worker-Token` (`hmac.compare_digest`), 64 KB payload cap, zero raw patient text logged (`input_sha256` only), strict `X-Session-Token` ownership, sliding-window rate limits, license isolation enforced.
