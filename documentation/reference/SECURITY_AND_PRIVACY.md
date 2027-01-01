# Security & Privacy Architecture (9.2.0)

## Trust Model Comparison
| Mode | Where Inference Runs | Raw Text Exposure | Browser Token Storage |
| --- | --- | --- | --- |
| `CLOUD_LITE` | Render ephemeral RAM (`900s` TTL) | Synthetic demo only | Memory only |
| Hosted UI + Paired Local | User `127.0.0.1` | Trusted hosted origin sees input | Memory only (`spc_*`, revoked on disconnect) |
| **`OFFLINE_LOCAL`** | User `127.0.0.1` same-origin | **Never leaves device** | Memory only |

## Defenses Implemented
- **Confirmation-first integrity**: HMAC-SHA256 proposal tags mandatory on `CONFIRM`/`REJECT` across legacy, conversation, and Cloud Lite routes.
- **Pairing defenses**: Exact origin allowlist (no `*`), loopback `Host` validation (DNS rebinding guard), single-use 8-char approval code (`120s` TTL), replay protection, rate limiting (`10/min`), major version gating, immediate revocation.
- **Model-pack safety**: Manifest schema validation, SHA-256 archive + per-file verification, disk-space check, path-traversal blocking (`..`/absolute), disallowed executable extension blocking (`.exe`/`.bat`/`.ps1`/`.dll`/etc.), atomic staging swap.
- **No silent cloud fallback**: Local disconnect pauses consultation rather than forwarding input to Render.
- **Offline verification**: `231` process-monitor samples (`239.77s`) across `full_backend` and `voice` worker showed `0` non-loopback connections (periodic polling cannot capture sub-second transient sockets).
- **Local storage disclosure**: SQLite retains typed session text until deletion or expiry; exports and same-volume recovery backups retain independent copies.
