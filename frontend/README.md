# SympAkin V6.0-A Virtual Hospital Frontend

Offline-capable React + TypeScript + Three.js / React Three Fiber frontend for the SympAkin Adaptive Medical Research Assessment Backend.

## Architecture Overview
- **Zero External Inference / Cloud Dependencies:** Connects exclusively to the local SympAkin FastAPI loopback server (`/api/*`, `/health/*`) via Vite proxy or same-origin hosting.
- **Content-Security-Policy:** Restricts scripts, styles, fonts, images, and network requests strictly to `'self'`, `data:`, and `blob:`. Fonts are bundled locally via `@fontsource-variable/inter`.
- **Confirmation-First Evidence Architecture (`DEF_01` Hardened):** `CONFIRM` payloads strip all editable fields (`proposal_id` + `action` only); corrections require explicit two-step `CORRECT` staging followed by explicit `CONFIRM`.
- **3D Doctor & Consultation Room:** Genuine rigged CC0 adult doctor character (`doctor_primary.glb` + LOD1/LOD2), facial morph targets, 15 skeletal animations driven deterministically by backend events via `DoctorStateMachine.ts`, bounded camera presets, adaptive quality tiers (`AUTO`, `HIGH`, `BALANCED`, `LOW`, `2D_FALLBACK`), and accessible 2D fallback (`doctor_fallback_portrait.svg`).

## Local Development Commands
```powershell
# Recommended one-command local launch (backend + CUDA NLP worker + frontend)
S:\SympAkin\scripts\start_sympakin_dev.ps1

# Verify environment & required local assets
S:\SympAkin\scripts\check_sympakin_environment.ps1

# Run strict TypeScript check, ESLint, Vitest unit tests, & production build
cd S:\SympAkin\frontend
npm run typecheck
npm run lint
npm test
npm run build
```

## Research Prototype Disclosure
SympAkin is an adaptive medical assessment research prototype only. It is **not** a licensed physician, **not** cleared for clinical diagnosis, and **not** intended for medical emergencies.
