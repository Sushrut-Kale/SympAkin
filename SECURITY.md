# Security Policy (SympAkin)

## Scope
SympAkin is a local-first research prototype for synthetic symptom assessment. It is **not** clinically validated and must **not** be used with real patient medical records or emergency cases.

## Reporting Vulnerabilities
Please do not disclose security issues publicly in issues or pull requests. Contact the maintainer (Sushrut Kale) privately via GitHub security advisories once published.

## Built-In Protections
- Confirmation-first HMAC-SHA256 proposal staging (zero automatic medical evidence commits).
- Loopback-only (`127.0.0.1`) Local Companion binding, DNS-rebinding `Host` guard, exact `Origin` allowlist, single-use 8-character approval code (`120 s` TTL), replay protection, rate limiting, and memory-only tokens enforced on **all** cross-origin `/api/v1/*` routes.
- Cloud Lite bounded streamed body limit (`16 KB`), ephemeral sessions (`900 s` TTL, max `100`), zero raw medical text logging.
- Model-pack SHA-256 verification, symlink rejection, duplicate-member rejection, archive-bomb size caps, path-traversal blocking, and executable extension blocking.
