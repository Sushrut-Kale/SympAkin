# SympAkin (v9.1.0)

An offline, multilingual, Akinator-inspired adaptive medical symptom assessment research platform integrating Bayesian probabilistic reasoning, expected information gain (EIG), local medical NLP, structured confirmation-first evidence handling, interactive 3D anatomy, and a rigged 3D digital human doctor.

> **Clinical Disclaimer:** SympAkin is a controlled research and educational prototype (`SYMPAKIN_V9_1_0_FINAL_RESEARCH`). It is **not** a licensed physician, **not** a medical device, and **not** clinically validated for diagnosis or treatment. Clinical gates `GATE_57`, `GATE_58`, and `GATE_59` remain `BLOCKED`.

## Key Features
- **100% Offline & Privacy-Preserving:** Zero external AI APIs, zero cloud speech/translation calls, loopback-only (`127.0.0.1`) serving, and privacy-safe diagnostics export.
- **Bayesian + EIG Adaptive Questioning:** 49-pathology DDXPlus calibrated model (`99.602%` full-info Top-1, `97.30%` adaptive Top-1 on `134,529` locked test cases) with frozen SHA-256-verified weights.
- **Multi-Engine Knowledge Graph:** `226,782` nodes and `1,121,757` edges across `13,079` research association candidates with strict score isolation.
- **Confirmation-First Evidence Architecture:** NLP and 3D anatomy extractions create `Pending Proposals` that require explicit user `CONFIRM`, `CORRECT`, or `REJECT` actions.
- **Multilingual Typed Support:** English, Hindi, Marathi, Romanized Hindi/Marathi, and code-switched inputs.
- **Local Speech Intelligence (Optional Edition B):** Whisper-large-v3-turbo English ASR (`5.04%` locked WER), Kokoro-82M EN/HI TTS, and Bol Marathi Q8 TTS. Hindi & Marathi voice ASR are disabled by default (`VOICE_LANGUAGE_RESTRICTED`).
- **Interactive 3D Virtual Hospital:** 163-bone rigged 3D doctor, 3D patient anatomy body map, adaptive quality tiers (`AUTO`, `HIGH`, `BALANCED`, `LOW`, `2D_FALLBACK`), and mobile responsive layout.

## Quick Start (Portable Release)
1. Extract `releases/v9.1.0/application/SympAkin-9.1.0-Research-Portable-Windows.zip` to any local directory.
2. Ensure Python 3.11+ or 3.13+ with dependencies from `requirements_v3_1.lock.txt` is available.
3. Double-click `Start-SympAkin.bat` (or run `python scripts/launch_sympakin.py --auto-port`).
4. Open `http://127.0.0.1:8000/`.

## Testing
- Backend & ML (`81` tests): `.\.venv\Scripts\python.exe -m pytest backend/tests ml/tests -q`
- Standard NLP (`45` tests): `.\.venv\Scripts\python.exe -m pytest nlp/tests --ignore=nlp/tests/test_v4_0_c_models.py -q`
- CUDA NLP (`7` tests): `.\.venv_nlp\Scripts\python.exe -m pytest nlp/tests/test_v4_0_c_models.py -q`
- Voice (`14` tests): `.\.venv_voice\Scripts\python.exe -m pytest voice/tests -q`
- Medical Data Repo (`20` tests): `.\.venv\Scripts\python.exe -m pytest medical_data_repository/10_tests/test_repository.py -q`
- Frontend (`41` tests): `cd frontend && npx eslint src && npx vitest run && npm run build`

## Licensing
Original SympAkin source code is licensed under the MIT License ([LICENSE](LICENSE)). Third-party models, datasets, fonts, 3D assets, and optional GPL-3.0 voice phonemization components retain their respective licenses; see `documentation/v9_1/FINAL_LICENSE_REGISTRY.csv` and `documentation/v9_1/FINAL_SBOM.json`.

## Citation
See [CITATION.cff](CITATION.cff). Author: Sushrut Kale (PRN: 202501110147, Division B).
