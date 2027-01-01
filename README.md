# SympAkin

**A hybrid cloud–edge medical symptom-assessment research platform combining confirmation-first Bayesian inference, adaptive expected information gain (EIG) questioning, local medical NLP, offline speech intelligence, interactive 3D anatomy, and a rigged virtual doctor.**

**Version `9.2.1` (`SYMPAKIN_V9_2_1_FINAL_HYBRID_RESEARCH`)** · Original frozen release [`releases/v9.1.0/`](releases/v9.1.0/) · Audit baseline [`releases/9.1.1rc1/`](releases/9.1.1rc1/) · Developer: **Sushrut Kale**

> **Research & Educational Disclaimer:** SympAkin is **not** a clinically validated diagnostic device and is **not** a replacement for a qualified physician. Public Cloud Lite runs synthetic research demonstrations only. For a medical emergency, contact local emergency services immediately.

![SympAkin Reception](releases/9.1.1rc1/portfolio/screenshots/01-reception.png)

## Live Deployment Links (Not Yet Publicly Deployed)

Deployment configurations are ready under [`deployment/`](deployment/), pending explicit authorization to publish:

- **Website (Vercel Hobby — non-commercial):** `[pending Vercel URL]`
- **Online Demo API (Render Free — 512 MB RAM):** `[pending Render URL]`
- **Download Centre & Releases (GitHub Releases):** `[pending GitHub Release URL]`
- **Recorded Walkthrough (Local WebM):** [`releases/9.1.1rc1/portfolio/consultation.webm`](releases/9.1.1rc1/portfolio/consultation.webm)

## Key Screenshots

| Reception | Confirmation-First Queue | Interactive 3D Anatomy | Safety Escalation |
| --- | --- | --- | --- |
| ![Reception](releases/9.1.1rc1/portfolio/screenshots/01-reception.png) | ![Confirmation](releases/9.1.1rc1/portfolio/screenshots/03-confirmation.png) | ![Anatomy](releases/9.1.1rc1/portfolio/screenshots/09-skeletal.png) | ![Safety](releases/9.1.1rc1/portfolio/screenshots/15-safety.png) |

## Why SympAkin?

Symptom extractors frequently confuse **negation**, **experiencer** ("my father has diabetes"), **temporality** ("chest pain last year"), **laterality** ("left knee, not right"), and **uncertainty**. In an adaptive interview, silently committing an extraction error corrupts both differential ranking and the next question asked.

SympAkin enforces a **confirmation-first HMAC-signed proposal boundary** before any observation enters the frozen Bayesian ledger, executes **100% locally** with zero external AI inference APIs, and pairs a **free static web showcase + lightweight synthetic Cloud Lite API** with a **downloadable Local Companion engine** for full offline privacy.

## Hybrid Cloud–Edge Architecture

```mermaid
flowchart LR
  User["User Browser"] --> Vercel["Vercel Static Frontend<br/>React 19 + Three.js + 3D Doctor"]
  Vercel -->|"Public Synthetic Demo (HTTPS)"| Render["Render Cloud Lite<br/>FastAPI + Demo Bayes (512 MB limit)"]
  Vercel -.->|"Opt-in Paired Loopback<br/>127.0.0.1 + 8-char code + Host/Origin check"| Comp["Local Companion<br/>Pairing + Pack Manager"]
  Comp --> LocalAPI["Local FastAPI Backend<br/>Frozen Bayesian + EIG + SQLite"]
  LocalAPI --> Workers["Optional Local AI Workers<br/>NLP / Whisper EN ASR / Kokoro + Bol MR TTS"]
  LocalAPI --> Packs["Modular Model Packs"]
  OfflineUI["Bundled Offline Frontend<br/>http://127.0.0.1:8000/"] --> LocalAPI
```

### Trust Boundaries

- **Cloud Lite (`CLOUD_LITE`)**: Stateless synthetic demo (8 illustrative scenarios, 12 symptoms, zero restricted datasets, zero personal health storage).
- **Hosted Frontend + Local Engine (`LOCAL_CORE` / `LOCAL_FULL`)**: Inference stays on `127.0.0.1`, paired with explicit single-use 8-character approval code and memory-only token (`X-Companion-Token`). No silent cloud fallback on disconnect.
- **Bundled Offline Frontend (`OFFLINE_LOCAL`)**: **Strongest privacy mode** — same-origin `127.0.0.1`, zero Vercel/Render/internet dependency.

## Operating Modes

| Capability | `CLOUD_LITE` | `LOCAL_CORE` | `LOCAL_FULL` | `OFFLINE_LOCAL` |
| --- | --- | --- | --- | --- |
| Installation required | None | Core ZIP + Python 3.13 | Core + optional packs | Core + optional packs |
| Reasoning model | 8-pattern synthetic demo | Frozen DDXPlus Bayes (49) | Frozen DDXPlus Bayes (49) | Same (installed) |
| Adaptive EIG questioning | Yes | Yes | Yes | Yes |
| Confirmation-first HMAC staging | Yes | Yes | Yes | Yes |
| Advanced neural NLP | No (`501`) | Optional | Yes (`.venv_nlp`) | Yes (if installed) |
| English Whisper ASR | No (`501`) | Optional | Yes (`1.51 GiB` pack) | Yes (if installed) |
| Hindi / Marathi ASR | Restricted | Restricted | Restricted (`HTTP 422`) | Restricted |
| Offline TTS (EN/HI Kokoro, MR Bol Q8) | No (`501`) | Optional | Yes (`.venv_voice`) | Yes (if installed) |
| 3D Doctor & Anatomy + 2D Fallback | Yes | Yes | Yes | Yes |
| Internet required | Yes | Optional | After setup: No | **No** |

All runtime availability is driven dynamically by `GET /api/v1/system/capabilities` (20 capabilities).

## Technology Stack

- **Frontend**: React 19, TypeScript 5.8, Vite 8, Tailwind CSS 4, Three.js 0.188, React Three Fiber 9, Zustand 5, TanStack Query 5, Zod 4.
- **Local Backend**: FastAPI, Uvicorn, Pydantic 2, NumPy, SQLite, DuckDB (optional research graph).
- **Cloud Lite Backend**: FastAPI, Uvicorn, Pydantic 2, NumPy, Starlette (zero PyTorch/CUDA/ONNX/DuckDB/PyMuPDF).
- **ML / NLP / Voice**: Log-space Bayesian inference, EIG entropy selection, curated deterministic rules, optional BiomedBERT hybrid NLP, optional `openai/whisper-large-v3-turbo` (EN), Kokoro v1.0 ONNX (EN/HI), Bol TTS Marathi Q8 ONNX (MR), optional IndicTrans2 200M.
- **Hosting Configs**: Vercel Hobby (non-commercial, `100 GB/mo`), Render Free (`512 MB RAM`, `0.1 CPU`, `15 min` spin-down), GitHub Releases (`< 2 GiB/asset`, unlimited CDN bandwidth).
- **Testing**: Pytest, Vitest, ESLint, Playwright, `axe-core` WCAG 2.0/2.1 AA.

## Quick Start

### 1. Run Local Core (Windows, Python 3.13)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_v3_1.lock.txt
.\.venv\Scripts\python.exe -m companion.launcher check
.\Start-SympAkin.bat
```

### 2. Run Cloud Lite Locally (Minimal 5-Package Environment)

```powershell
py -3.13 -m venv .venv_cloud
.\.venv_cloud\Scripts\python.exe -m pip install -r deployment\render\requirements-cloud-lite.txt
.\.venv_cloud\Scripts\python.exe -m uvicorn backend.cloud_lite.app:app --host 127.0.0.1 --port 8080 --no-access-log
```

### 3. Frontend Development & Production Build

```powershell
cd frontend
npm ci
npm run build
npm test
npm run lint
```

## Medical Reasoning Overview

For confirmed findings $E$ and pathology $d$, SympAkin computes normalized log-space posteriors with temperature scaling $T$ and selects the next question maximizing expected information gain:

$$I(q) = H(D \mid E) - \sum_v P(v \mid E, q)\, H(D \mid E, q, v)$$

`UNCERTAIN` and `UNKNOWN` answers remain explicitly distinct from `ABSENT`. Optional graph association scores never merge into Bayesian probabilities.

## Verified Evaluation & Performance

### Historical Locked Synthetic Benchmark (DDXPlus — Frozen Model)

| Protocol | Synthetic Cases | Top-1 Accuracy |
| --- | ---: | ---: |
| Full information | 134,529 | 99.602% |
| Adaptive, 5 questions | 2,000 | 79.50% |
| Adaptive, 10 questions | 2,000 | 94.75% |
| Adaptive, 15 questions | 2,000 | 97.95% |
| Adaptive, 20 questions | 2,000 | 97.35% |

*Not clinical diagnostic accuracy. Adaptive Top-1 dips slightly between 15 and 20 questions.*

### Engineering Verification (9.1.1rc1 Baseline & 9.2.0 Hybrid Additions)

- **9.1.1rc1 Python / Frontend / Browser**: **170/170** Python tests, **41/41** Vitest tests, ESLint exit `0`, **21-step** packaged browser journey (`0` JS/HTTP/external errors), **0** automated `axe-core` WCAG 2.0/2.1 AA violations across 6 routes, **0** overflows across 8 viewports (`360–2560 px`).
- **9.1.1rc1 Local Core Performance** (RTX 5050 Laptop, 15.71 GB RAM, Intel UHD headless D3D11): cold startup `2.08 s`, warm RSS `349.04 MB`, `start+NLP` p50 `37.8 ms`, `confirm+EIG` p50 `25.5 ms`, Bayesian posterior+entropy p50 `0.037 ms`, EIG p50 `0.227 ms`, consultation `58.16 FPS`, body map `59.39 FPS`.
- **Sustained Workloads**: Low-resource 2D passed **`904.78 s`** (`136` cycles, `0` failures). Hardware soak (`9.1.1rc1`) was stopped early at user request at **`826.83 s / 3,600 s`** (`126` cycles, `0` failures; Gate 43 remains honestly open until a full 3,600 s run executes).
- **9.2.1 Hybrid Tests, Multi-Browser & Post-Change Regression**: **`175/175`** Python tests passed (`hybrid`: 5, `backend-ml`: 84, `repository`: 20, `nlp`: 45, `neural`: 7, `voice`: 14), **`46/46`** Vitest tests, Chrome `159` + Edge `159` passed (`0` errors). See [`releases/9.2.1/evidence/FINAL_EXECUTION_REPORT.md`](releases/9.2.1/evidence/FINAL_EXECUTION_REPORT.md).

## Project Structure

```text
SympAkin/
├── README.md, LICENSE, CHANGELOG.md, CITATION.cff, pyproject.toml, Start-SympAkin.bat
├── backend/
│   ├── app/              # Local FastAPI core, Bayesian/EIG, safety, SQLite, system/capabilities.py
│   └── cloud_lite/       # Minimal Render synthetic demo backend (zero heavy deps)
├── companion/            # Pairing security, model-pack manager, first-run launcher CLI
├── frontend/             # React 19 + Three.js + Routes (/downloads, /connect, /consultation, /body-map)
├── ml/ nlp/ voice/       # Research ML, deterministic + neural NLP, offline ASR/TTS workers
├── deployment/           # vercel/, render/, local/, release/ blueprints & guides
├── scripts/              # build_candidate.py, export_deployment.py, launch_sympakin.py
├── documentation/        # Canonical guides/, architecture/, reference/, research/
└── releases/             # Frozen v9.1.0/, audit 9.1.1rc1/, hybrid candidate 9.2.0/
```

## Documentation Index

Start at [`documentation/README.md`](documentation/README.md) for:
- **Guides**: [User Guide](documentation/guides/USER_GUIDE.md) · [Installation](documentation/guides/INSTALLATION_GUIDE.md) · [Developer Guide](documentation/guides/DEVELOPER_GUIDE.md) · [Deployment Guide](documentation/guides/DEPLOYMENT_GUIDE.md) · [Troubleshooting](documentation/guides/TROUBLESHOOTING.md)
- **Architecture**: [Hybrid Architecture](documentation/architecture/HYBRID_ARCHITECTURE.md) · [Medical Reasoning](documentation/architecture/MEDICAL_REASONING.md) · [NLP](documentation/architecture/NLP_SYSTEM.md) · [Voice & Animation](documentation/architecture/VOICE_AND_ANIMATION.md) · [3D & Anatomy](documentation/architecture/THREE_D_AND_ANATOMY.md)
- **Reference**: [API Reference](documentation/reference/API_REFERENCE.md) · [Security & Privacy](documentation/reference/SECURITY_AND_PRIVACY.md) · [Licensing & Registries](documentation/reference/LICENSING_AND_REGISTRIES.md)
- **Research**: [Evaluation & Limitations](documentation/research/EVALUATION_AND_LIMITATIONS.md)

## Known Limitations

- Not clinically validated (clinician review of NLP/red flags, prospective clinical trials, authentic medical speech, and native-speaker translation review remain external blockers).
- Hindi and Marathi ASR exceed the 20% WER threshold and remain disabled by default.
- Signed Windows EXE installer unavailable (missing tooling / WDAC restrictions); Core ZIP requires Python 3.13.
- Render free tier sleeps after 15 min inactivity (`512 MB RAM`, `0.1 CPU`, `5 GB/mo`). Vercel Hobby is strictly non-commercial.
- Live Linux/Render container RSS and cross-browser hosted-to-local pairing permissions remain pending live hosting authorization.
- Manual screen-reader evaluation (NVDA/JAWS/VoiceOver) remains outstanding.

## License & Citation

SympAkin source code is licensed under the [MIT License](LICENSE). Third-party datasets, pretrained models, voices, and 3D assets retain their own terms — see [`releases/9.1.1rc1/evidence/FINAL_LICENSE_REGISTRY.csv`](releases/9.1.1rc1/evidence/FINAL_LICENSE_REGISTRY.csv) and [`CITATION.cff`](CITATION.cff).

**Developer:** Sushrut Kale
