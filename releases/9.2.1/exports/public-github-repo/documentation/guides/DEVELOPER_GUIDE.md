# Developer Guide (SympAkin 9.2.0)

## Environments
| Environment | Purpose | Lockfile / Setup |
| --- | --- | --- |
| `.venv` | Core backend, ML, deterministic NLP, repository tests | `requirements_v3_1.lock.txt` |
| `.venv_cloud` | Minimal Cloud Lite test/verification venv (5 packages) | `deployment/render/requirements-cloud-lite.txt` |
| `.venv_nlp` | Optional BiomedBERT neural NLP tests | Research checkout |
| `.venv_voice` | Optional Whisper EN ASR + Kokoro EN/HI + Bol MR Q8 TTS | Research checkout |
| `frontend/node_modules` | React 19 + Three.js + Vite + Vitest + ESLint + Playwright | `npm ci` |

## Common Commands
- **Backend + ML tests (84)**: `.\.venv\Scripts\python.exe -m pytest backend/tests ml/tests`
- **Hybrid 9.2 tests**: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_v9_2_hybrid_and_pairing.py`
- **Deterministic NLP tests (45)**: `.\.venv\Scripts\python.exe -m pytest nlp/tests --ignore=nlp/tests/test_v4_0_c_models.py`
- **Frontend build/test/lint**: `cd frontend; npm run build; npm test; npm run lint`
- **Deterministic deployment exports**: `.\.venv\Scripts\python.exe scripts\export_deployment.py`
- **Build Core candidate ZIP**: `.\.venv\Scripts\python.exe scripts\build_candidate.py`
