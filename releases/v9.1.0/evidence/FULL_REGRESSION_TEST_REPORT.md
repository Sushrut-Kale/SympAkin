# SympAkin V9.1.0 — Full Post-Cleanup Regression Test Report

Generated: `2026-12-31T15:25:22.029793+00:00`

## 1. Python Post-Cleanup Test Suites (167/167 PASS)

| JUnit XML | Subsystem | Tests | Failures | Errors | Skipped | Duration (s) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `junit_backend_ml.xml` | Backend, ML, Safety & Packaging (.venv) | 81 | 0 | 0 | 0 | 215.87 |
| `junit_med_repo.xml` | Medical Data Repository (.venv) | 20 | 0 | 0 | 0 | 37.16 |
| `junit_nlp.xml` | Standard NLP (.venv_nlp) | 45 | 0 | 0 | 0 | 122.33 |
| `junit_nlp_cuda.xml` | CUDA NLP (.venv_nlp) | 7 | 0 | 0 | 0 | 20.39 |
| `junit_voice.xml` | Offline Voice ASR/TTS (.venv_voice) | 14 | 0 | 0 | 0 | 118.55 |
| **Total** | **All Python Subsystems** | **167** | **0** | **0** | **0** | **514.30** |

## 2. Frontend Regression (41/41 PASS)

- `npx eslint src`: PASS (0 errors; note `npm run lint` includes `frontend/e2e/*.mjs` which lacks Node globals in ESLint config).
- `npm run typecheck` (`tsc --noEmit`): PASS (0 errors).
- `npm run test` (`vitest run`): PASS — 9 test files, 41/41 tests passed in 4.53s.
- `npm run build` (`tsc -b && vite build`): PASS — production bundle under `frontend/dist/`.

## 3. Browser & Packaged Verification

- Historical Playwright suites retained: V8.0 (105 scenarios), V8.1 (22 scenarios), V9.0 packaged verification.
- V9.1 live packaged browser audit on `SympAkin-9.1.0-Research-Portable-Windows`: 0 console/page errors, all routes verified (`/`, `/consultation`, `/body-map`, `/assessment/*`, `/settings`, `/privacy`, `/system`), version `9.1.0` confirmed.
