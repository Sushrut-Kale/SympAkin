# Changelog

## 9.1.1rc1 (2027-01-01)

Independent full-project audit, repair, optimization, accessibility remediation, and verification candidate. Frozen release `v9.1.0` and model weights remain preserved.

- **Evidence integrity & API**: Delegated legacy `/api/v1/assessment/start` to confirmation-first staging (RC-1), enforced HMAC authenticity tags on confirmation (RC-2), atomic key initialization (RC-3), rollback on failed opening turn (RC-4), fixed HTTP 409 on opening correction cues (RC-5), separated short negation cues (RC-6), separated nausea/vomiting mappings (RC-7), fixed negated laterality overwrite (RC-8), and fixed unsupported anatomy note response flags (RC-9).
- **Privacy, security & ops**: Token-preserving delete failure handling (RC-10), route-template logging (RC-11), startup expired-session purge (RC-12), bounded launcher supervision (RC-13), static GET rate-limit separation & local WASM CSP (RC-14), TTS readiness check before auto-narration (RC-15), and decoupled core summary from optional graph tables (RC-16).
- **UI, 3D & accessibility**: Material ownership & teardown disposal (RC-17), posterior anatomy labeling & removed default chest fallback (RC-18), removed arbitrary reception defaults (RC-19), and WCAG 2.0/2.1 AA contrast and form-labeling repairs (0 axe-core violations across 6 routes).
- **Docs, voice & licensing**: Corrected benchmark denominator conflation (RC-20: 99.602% on 134,529 full-info vs. 97.35% at 20q on 2,000 adaptive), documented SQLite persistence (RC-21), verified configured `openai/whisper-large-v3-turbo` on CUDA (RC-22), resolved ESLint harness issues (RC-23), verified local license files for SIDER, MedQuAD, MTS-Dialog, NCBI Disease, `kokoro-onnx`, and `webgl-constants`, and flagged unresolved dataset rights plus AGPL/GPL packages.

## [9.1.0] - 2026-12-31 (SYMPAKIN_V9_1_0_FINAL_RESEARCH)
- Final release closure, independent qualification, repository unification, and project freeze.
- Reconciled all 167 Python tests, 41 frontend unit tests, and Playwright browser regressions post-cleanup.
- Completed deep repository cleanup, SHA-256-verified archival (`S:/SympAkin-Archive/`), and storage optimization.
- Re-audited eSpeak-NG GPL-3.0 runtime requirements, medical data distribution registry, third-party licenses, and CycloneDX SBOM.
- Generated academic submission package (`releases/v9.1.0/academic/`), portfolio package (`releases/v9.1.0/portfolio/`), and final portable release (`releases/v9.1.0/application/`).
- Preserved clinical blockers (`GATE_57`, `GATE_58`, `GATE_59`), HI/MR voice ASR restrictions, and Windows EXE installer blocker status honestly.

## [9.0.0] - 2026-12-31 (SYMPAKIN_V9_0_0_RESEARCH)
- Initial portable packaging, path portability (`SYMPAKIN_ROOT`, `SYMPAKIN_DATA_DIR`), FastAPI SPA serving, and one-click `Start-SympAkin.bat` launcher.

## [8.1.0] - 2026-12-30 (SYMPAKIN_FULL_SYSTEM_V8_1_RC1)
- Resolved Marathi Bol Q8 TTS timeout (`V8_DEF_14`) and Whisper-large-v3-turbo EN ASR identity (`V8_DEF_15`).
- Completed 3,600.8s hardware workload and 902.1s low-resource workload.
