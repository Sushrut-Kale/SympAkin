# SympAkin 9.2.0 — Hybrid Cloud–Edge Addendum (Academic Suite)

The richer V9.1.0 academic project report, research paper, 22-slide presentation, 105-question viva guide, mathematical foundations, literature matrix, and 14 Mermaid diagrams are preserved verbatim in this directory.

## Corrections & Additions in 9.2.0
- **Benchmark denominator correction (RC-20)**: Full-information synthetic evaluation = **99.602% on 134,529 cases**; adaptive evaluations = **79.50% (5q), 94.75% (10q), 97.95% (15q), 97.35% (20q) on 2,000 cases per budget**.
- **Marathi TTS routing correction (Discrepancy #1)**: Confirmed Marathi uses **Bol TTS Marathi Q8 ONNX** (`mm_vivek`/`mf_asha`); fixed `voice/workers/voice_worker_server.py` so `language="mr"` routes deterministically without silent English Kokoro fallback.
- **Hybrid Cloud–Edge Architecture**:
  - **Vercel Hobby** static frontend (strictly non-commercial, 100 GB/mo bandwidth).
  - **Render Free** lightweight Cloud Lite API (512 MB RAM, 0.1 CPU, 15 min idle spin-down, 5 GB/mo bandwidth; 5-package closure with 8-pattern synthetic demo model — zero restricted datasets).
  - **GitHub Releases** modular packs (`< 2 GiB/asset`, unlimited bandwidth; `Whisper-large-v3-turbo-local-ASR.zip` = `1.51 GiB` fits as Release asset, excluded from Git repo).
  - **Local Companion & Zero-Trust Loopback Pairing**: `127.0.0.1` only, exact origin allowlist, loopback `Host` header validation, single-use 8-char code (`120s` TTL), replay protection, memory-only token, no silent cloud fallback, mandatory bundled offline frontend fallback.
- **Cost & Limitations**: Zero paid infrastructure required for non-commercial research demo. Live Linux/Render deployment, clinical review, authentic medical speech evaluation, manual screen-reader evaluation, and signed Windows EXE installer remain open/external.
