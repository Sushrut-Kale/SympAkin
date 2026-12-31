# SympAkin V9.1.0 — Consolidated Technical Documentation

**Release:** `SYMPAKIN_V9_1_0_FINAL_RESEARCH` (`9.1.0`)  
**Classification:** Controlled Local Research Application (Not Clinically Validated)  
**Author:** Sushrut Kale (PRN: `202501110147`, Division B)

---

## 1. Project Overview
SympAkin is an offline, multilingual, Akinator-inspired adaptive medical symptom assessment research platform integrating Bayesian probabilistic reasoning, Expected Information Gain (EIG), local medical NLP, structured confirmation-first evidence handling, interactive 3D anatomy, and a rigged 3D digital human doctor.

## 2. Installation Guide
### Portable Research Release (Edition A)
1. Extract `releases/v9.1.0/application/SympAkin-9.1.0-Research-Portable-Windows.zip` to any local directory (spaces and Unicode paths supported).
2. Ensure Python 3.11+ or 3.13+ with dependencies from `requirements_v3_1.lock.txt` is available.
3. Run `Start-SympAkin.bat` (or `python scripts/launch_sympakin.py --auto-port`).
4. Open `http://127.0.0.1:8000/`.

### Developer Source Setup (Edition C)
1. Extract `releases/v9.1.0/developer/SympAkin-9.1.0-Developer-Source.zip`.
2. Restore isolated Python environments (`.venv`, `.venv_nlp`, `.venv_voice`) from lockfiles (`requirements_v3_1.lock.txt`, `requirements_v4_0_c_train.lock.txt`).
3. Build frontend: `cd frontend && npm ci && npm run build`.

## 3. User Manual
1. **Reception (`/`)**: Review the clinical research disclaimer, enter optional age/sex/initial complaint, and click **Start Consultation**.
2. **Consultation Room (`/consultation/:id`)**: Enter symptoms via text (EN/HI/MR) or English ASR (editable before submit). Review **Pending Proposals** and explicitly **Confirm**, **Correct**, or **Reject** each extracted observation. Answer adaptive EIG questions.
3. **3D Body Map (`/body-map`)**: Inspect the 66-region patient-perspective 3D anatomy model (or 2D accessible fallback) across Surface, Skeletal, Muscular, and Organ layers to generate spatial symptom proposals.
4. **Assessment Summary (`/assessment/:id`)**: Review confirmed present/absent/uncertain observations, emergency escalation notices, and export or delete the local session.
5. **Settings (`/settings`), Local Privacy (`/privacy`), System Status (`/system`)**: Configure graphics tier (`AUTO`, `HIGH`, `BALANCED`, `LOW`, `2D_FALLBACK`), language, and export privacy-safe diagnostics JSON.

## 4. Developer Guide
- **Backend**: FastAPI (`backend/app/`) serving REST APIs and static SPA (`frontend/dist/`).
- **ML/Reasoning**: `ml/` with frozen V3.1 Bayesian/EIG weights (`artifacts/models/ddxplus_bayesian_eig_v3/model_weights.npz`).
- **NLP & Voice**: `nlp/` and `voice/` isolated in `.venv_nlp` and `.venv_voice` for CUDA/WDAC compatibility.
- **Portable Paths**: Resolved dynamically via `SYMPAKIN_ROOT` and `SYMPAKIN_DATA_DIR` (`backend/app/core/paths.py`).

## 5. Architecture Documentation
See editable Mermaid/SVG diagrams in `releases/v9.1.0/academic/diagrams/`:
- Overall System Architecture, Medical Reasoning Pipeline, Adaptive EIG Selection, Evidence Confirmation Flow, NLP & Multilingual Pipeline, Speech-in/Speech-out Flow, 3D Doctor State Machine, Anatomy Integration, Session Lifecycle, Security Boundaries, and Portable Deployment.

## 6. API Reference
- `GET /health/ready` — Readiness, SQLite WAL integrity, loaded model identity.
- `GET /api/v1/system/about` — Version (`9.1.0`), hardware profile, offline flags, privacy-safe diagnostics.
- `POST /api/v1/conversation/start` — Create session (returns `session_id`, `session_token`, initial proposals).
- `POST /api/v1/conversation/{id}/message` — Submit message or `proposal_actions` (`CONFIRM`, `CORRECT`, `REJECT`) with `expected_revision` and `X-Session-Token`.
- `GET /api/v1/conversation/{id}/summary` — Retrieve structured summary.
- `DELETE /api/v1/conversation/{id}` — Permanently delete local session.
- `POST /api/v1/voice/transcribe` — English ASR only (`403` for restricted `hi`/`mr`).
- `POST /api/v1/voice/synthesize` — Offline TTS (Kokoro EN/HI, Marathi Bol Q8).

## 7. Medical Reasoning Documentation
- **Frozen Model**: `LogSpaceBernoulliNaiveBayes_TemperatureScaled_EIG` (`v3.0.0`, `T = 1.0073`, Laplace `alpha = 1.0`, `49` pathologies, `363` tokens / `223` base evidences).
- **SHA-256**: `bed9633e70e3895b4f1917de858e113ac62dffb73d391f25713f8d3e8d771462` (verified unchanged).
- **Knowledge Graph**: `226,782` nodes, `1,121,757` edges, `13,079` association candidates; strictly isolated from Bayesian posteriors.

## 8. NLP and Speech Architecture
- **English NLP**: BiomedBERT NER + BGE semantic retrieval + NegEx-style assertion rules.
- **Multilingual**: IndicTrans2 (EN↔HI/MR), Aksharantar transliteration (Romanized HI/MR).
- **Speech**: Whisper Large V3 Turbo (EN ASR), Kokoro-82M ONNX (EN/HI TTS), Marathi Bol Q8 ONNX (MR TTS, 6 intra-op threads). HI/MR ASR disabled by default (`403`).

## 9. Dataset and Model Registry
- Canonical registries: `documentation/v9_1/DISTRIBUTION_ALLOWLIST.json`, `documentation/v9_1/FINAL_LICENSE_REGISTRY.csv`, `documentation/v9_1/PROTECTED_FILES_MANIFEST.json`.
- `147` historical dataset entries audited: `111` excluded from distribution, `35` research-distributable with attribution, `1` DDXPlus-derived frozen-model-only entry.

## 10. Evaluation Report
See `FULL_REGRESSION_TEST_REPORT.md`, `FINAL_PERFORMANCE_RESULTS.json`, `PACKAGED_3600S_WORKLOAD.json`, and `LOW_RESOURCE_900S_WORKLOAD.json`.
- Python post-cleanup tests: `167/167 PASS`.
- Frontend Vitest: `41/41 PASS`; TypeScript: `0` errors; `eslint src`: `0` errors.

## 11. Security and Privacy Report
See `SECURITY_AND_PRIVACY_REPORT.md`, `EVIDENCE_SECURITY_REPORT.json`, and `OS_LEVEL_OFFLINE_AUDIT.json`.
- Loopback-only (`127.0.0.1`), `120 req/min` rate limit, `0` external network connections, HMAC-signed proposals, zero patient text in diagnostics.

## 12. Licensing and Attribution
- Original code: MIT (`LICENSE`).
- Third-party: See `FINAL_LICENSE_REGISTRY.csv` and `FINAL_SBOM.json` (BodyParts3D `CC-BY-SA-2.1-JP`, MakeHuman `CC0-1.0`, DDXPlus `CC BY 4.0`, optional eSpeak-NG `GPL-3.0` excluded from Edition A).

## 13. Clinical Limitations
See `CLINICAL_LIMITATIONS_REGISTER.md` (`GATE_57`, `GATE_58`, `GATE_59` remain open external blockers).

## 14. Reproducibility Guide
All training/eval splits are hash-isolated (`V2_FROZEN_2026_12_24`, `train_fit_923032_4bbdbc03eff73e10`). Lockfiles and `pyproject.toml` pin dependencies.

## 15. Troubleshooting Guide
- **Port conflict**: Launcher exits with code `2` or use `--auto-port`.
- **Voice worker unavailable in Edition A**: Expected when GPL-3.0 `espeak-ng`/`phonemizer` is excluded; typed consultation remains 100% functional.
- **Low GPU/WebGL**: Switch to `2D_FALLBACK` in Settings.

## 16. Release Notes & 17. Final Project Status
See `releases/v9.1.0/RELEASE_NOTES.md`, `FINAL_PROJECT_STATUS_V9_1.md`, and `V9_1_ACCEPTANCE_GATES.json`.
