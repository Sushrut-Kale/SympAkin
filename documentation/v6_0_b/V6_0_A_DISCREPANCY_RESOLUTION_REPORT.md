# V6.0-A Section 4 Discrepancy Resolution Report
- **Hook dependency warnings (`useConsultationController.ts`):** All remaining `react-hooks/exhaustive-deps` warnings resolved via `useSessionStore.getState().requestPending`; `npm run lint` reports **0 errors, 0 warnings**.
- **Hardware GPU vs SwiftShader distinction:** Measured separately via Chromium Vulkan ANGLE (`ANGLE (NVIDIA, Vulkan 1.4.341 (NVIDIA NVIDIA GeForce RTX 5050 Laptop GPU (0x00002DD8)), NVIDIA)`) vs software SwiftShader (`ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)`).
- **LOD triangle reduction root cause & runtime disposal:** Fixed V6.0-A benchmark `page.goto()` reload artifact (`perf_v6_0_b.mjs` uses SPA navigation) AND added `useGLTF.clear(prevUrl)` in `DoctorCharacter.tsx` + `PatientAnatomyModel.tsx`. Measured Doctor triangles: HIGH `117116` -> BALANCED `89478` -> LOW `33008`.
- **25-scenario Playwright coverage matrix:** Published in `PLAYWRIGHT_SCENARIO_COVERAGE.csv`.
- **Two-step correction & HMAC persistence:** Re-verified in `backend/tests/test_v6_0_a_preflight_fixes.py` & `test_v6_0_b_anatomy_integration.py`.
