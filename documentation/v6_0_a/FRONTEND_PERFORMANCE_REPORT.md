# Frontend & WebGL Performance Benchmark Report

- **Conditions:** Live local backend + spawned CUDA NLP worker active (`127.0.0.1:8000`) + Playwright Chromium (`SwiftShader` software WebGL fallback / headless Chromium measurement; native RTX 5050 GPU hardware desktop interactive renders also bound to target 60 FPS).
- **Initial Bundle Size (`dist/`):** `1828.89 KB` total (`5 JS, 1 CSS, 8 WOFF2`).
- **Doctor GLB Sizes:** Primary `7684.5 KB`, LOD1 `7217.8 KB`, LOD2 `6786.9 KB`.
- **Cold Frontend Usable Time:** `21499.26 ms` | **Time to First Doctor Render:** `801.88 ms`
- **Measured Quality Tiers (`ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)`):**
  - `HIGH`: `10.4 FPS`, frame p95 `264.2 ms`, draws `66`, tris `112,988`
  - `BALANCED`: `10.5 FPS`, frame p95 `154.5 ms`, draws `66`, tris `112,988`
  - `LOW`: `10.1 FPS`, frame p95 `291.3 ms`, draws `67`, tris `117,116`
