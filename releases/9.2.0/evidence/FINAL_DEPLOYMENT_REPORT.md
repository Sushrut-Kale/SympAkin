# SympAkin 9.2.0 — Final Hybrid Cloud–Edge Deployment Report

**Classification:** `SYMPAKIN — HYBRID DEPLOYMENT READY WITH DOCUMENTED LIMITATIONS` (`Option C`)  
**Generated:** 2027-01-01T17:56:50Z · **Published / Deployed Live:** `false` (no unauthorized public push/deploy executed)

## Architecture Summary
- **Vercel Static Frontend (`releases/9.2.0/exports/vercel-frontend/`)**: React 19 + Three.js + 3D Doctor + Anatomy + `/downloads` + `/connect` + `ConnectionStatusPill`. `109` files (`42.83 MB`), secret scan clean. Official Hobby limits verified: non-commercial only, `100 GB/mo`, `1M CDN req/mo`, `100 deploys/day`.
- **Render Cloud Lite Backend (`releases/9.2.0/exports/render-cloud-lite/`)**: Minimal `14`-file (`46.8 KB`) export with 5 pinned core packages (`16` total incl. transitive + pip, **zero** PyTorch/CUDA/DuckDB/ONNX/PyMuPDF). 8-pattern synthetic demo Bayesian model, HMAC confirmation-first staging, safety screen, explicit `501` for heavy features. Official Free limits verified: `512 MB RAM`, `0.1 CPU`, `15 min` spin-down, `5 GB/mo` outbound bandwidth, `750 hrs/mo`.
- **Measured Cloud Lite (Windows Python 3.13 proxy — Linux container NOT tested locally, WSL/Docker absent)**: cold startup **`564.86 ms`**, idle tree RSS **`63.7 MB`**, warm tree RSS **`65.98 MB`**, peak tree RSS **`66.38 MB`** (**`445.62 MB`** headroom vs. `512 MB`), `start+NLP` p50 **`13.84 ms`**, `confirm+EIG` p50 **`13.75 ms`**.
- **Local Companion & Pairing (`companion/`)**: Strict `127.0.0.1` loopback binding, exact origin allowlist, DNS rebinding `Host` guard, single-use 8-character approval code (`120s` TTL), replay protection, rate limiting (`10/min`), major version gating, memory-only `spc_*` token, revocation, **no silent cloud fallback**, mandatory bundled offline frontend fallback.
- **Modular Model Packs (`MODEL_PACK_REGISTRY.json`)**: `6` packs defined with honest sizes, SHA-256, prerequisites, licenses, and redistribution eligibility (`sympakin-core`, `sympakin-asr-en`, `sympakin-tts-pack`, `sympakin-nlp-advanced`, `sympakin-multilingual`, `sympakin-research-extensions`).
- **Discrepancies Resolved**:
  - Discrepancy #1 (Marathi TTS): Confirmed Marathi uses **Bol TTS Marathi Q8 ONNX**; patched `voice/workers/voice_worker_server.py` to route `language="mr"` explicitly without English Kokoro fallback and return `"language"`.
  - Discrepancy #11 (Academic richness): Preserved full richer V9.1.0 academic suite (`13.7 KB` report, `10.5 KB` paper, `22`-slide PPTX, `105`-Q&A viva guide, `14` `.mmd` diagrams) plus `HYBRID_ARCHITECTURE_ADDENDUM.md`.
- **Git Storage Audit**: `.git/` = **`9.15 GB`** (`3` orphaned temp garbage files totaling `904.99 MB` flagged; NOT deleted without explicit authorization).
- **Packages**: Core ZIP `SympAkin-9.2.0-Windows-Core.zip` (`24,360,046` bytes, `356` verified payloads, SHA-256 `494bded16ffef53e2cb426262dc8acfb395dd7294f7558212d3ea00ea10ca1bd`); Developer ZIP `SympAkin-9.2.0-Developer.zip` (`25,603,602` bytes, `1896` entries, SHA-256 `e275ce85279a2de2af11b347401756b4a5e4bcac7a83fd345aa65d79ef76a006`).
- **Live Browser Check (`hybrid-browser-smoke.json`)**: Routes `['/', '/downloads', '/connect']`, capabilities `{'operating_mode': 'LOCAL_CORE', 'execution_profile': 'LOCAL_GPU_HIGH', 'count': 20, 'available': 11}`, errors `[]`, HTTP errors `[]`, external `[]`, mobile overflows `[]`.
