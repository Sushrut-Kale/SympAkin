# SympAkin

SympAkin is a local research application for studying how a computer can ask useful follow-up questions about a synthetic symptom history. A React consultation room connects a rigged doctor and an interactive body map to a FastAPI service. The service separates proposed observations from the evidence used by a frozen Bayesian model.

**Current candidate 9.1.1rc1** · [Engineering report and release decision](releases/9.1.1rc1/evidence/FINAL_PROJECT_REPORT.md) · [60 acceptance gates](releases/9.1.1rc1/evidence/FINAL_ACCEPTANCE_GATES.json) · [Frozen V9.1 release](releases/v9.1.0/)

![Reception for the local research consultation](releases/9.1.1rc1/portfolio/screenshots/01-reception.png)

## Run the Windows research core

Extract the [Windows core ZIP](releases/9.1.1rc1/application/SympAkin-9.1.1rc1-Windows-Core.zip) into a writable directory. From PowerShell in that directory, install the pinned dependencies once using Python 3.13. Installation requires a package index or an equivalent local wheel cache.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_v3_1.lock.txt
.\Start-SympAkin.bat
```

The launcher chooses an available loopback port and opens the local interface. Use synthetic cases. Read the research notice, enter “I have fever but no cough,” and start the consultation. Review the two proposals separately. Answer a question, open the body map, and finish to inspect the summary. **Delete session** removes the session from the application. Local SQLite storage can hold the typed complaint and observations until deletion or expiry. Exported files and backups have their own lifetimes.

## What the editions contain

| Capability | Windows core | Local research checkout |
| --- | --- | --- |
| Bayesian model and adaptive question selection | Bundled weights for 49 synthetic pathologies | Same frozen model |
| Typed consultation, body map, doctor and summary | Bundled local UI, curated terminology and localization | Extended terminology and optional worker integrations |
| Graph associations | Omitted from this edition | Requires the integrated research tables |
| ASR and TTS | Requires a separate local installation | Optional speech models and isolated worker environment |
| Hindi and Marathi speech recognition | Restricted by default | Restricted by default |

A limited vocabulary can leave a complaint unresolved. A rendered control alone does not establish that a worker or language is available. Check System Status before demonstrations. Synthetic model scores have no validated interpretation as patient risk.

## Frozen benchmark

| DDXPlus evaluation | Cases | Top-1 |
| --- | ---: | ---: |
| Full information | 134,529 | 99.602% |
| Adaptive, 5 questions | 2,000 | 79.50% |
| Adaptive, 10 questions | 2,000 | 94.75% |
| Adaptive, 15 questions | 2,000 | 97.95% |
| Adaptive, 20 questions | 2,000 | 97.35% |

These values were read from the frozen evaluation. This engineering audit did not retrain the model or rerun the locked split. [Machine-readable benchmark](benchmarks/results/locked_test_results.json)

## Source and evidence

- [Canonical guides](documentation/current/README.md) cover architecture, API use, local storage, development, tests and troubleshooting.
- [Regression evidence](releases/9.1.1rc1/evidence/FINAL_TEST_REPORT.md), [workload measurements](releases/9.1.1rc1/evidence/FINAL_PERFORMANCE_REPORT.md) and [package checksums](releases/9.1.1rc1/SHA256SUMS.txt) identify the tested scope.
- [Portfolio](releases/9.1.1rc1/portfolio/README.md) contains actual screenshots and a recorded walkthrough. [Academic materials](releases/9.1.1rc1/academic/) contain the engineering report, manuscript, presentation and viva preparation.
- `backend/`, `ml/`, `nlp/` and `voice/` contain service and model code. `frontend/` contains the UI. `medical_data_repository/`, `experiments/` and `benchmarks/` support research. Historical releases remain under `releases/`.
- SympAkin source uses the [MIT License](LICENSE). Third-party data, models, fonts and artwork have separate terms. [License inventory](releases/9.1.1rc1/evidence/FINAL_LICENSE_REGISTRY.csv) · [Citation and author](CITATION.cff)

Clinical use requires independent medical, language, safety, ethical and regulatory evaluation. This candidate is for controlled research and education.
