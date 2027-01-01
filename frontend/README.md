# SympAkin Virtual Hospital Frontend (`9.2.1`)

Hybrid cloud–edge React 19 + TypeScript + Three.js / React Three Fiber frontend for SympAkin (`CLOUD_LITE`, `LOCAL_CORE`, `LOCAL_FULL`, and `OFFLINE_LOCAL`).

## Architecture Overview
- **Zero External AI Inference:** Connects either to the lightweight synthetic Cloud Lite API (opt-in online demo) or to the loopback SympAkin FastAPI backend (`127.0.0.1`) with explicit pairing and no silent cloud fallback.
- **Content-Security-Policy:** Restricts scripts, styles, fonts, images, and network requests strictly via `vercel.json` / local headers. Fonts are bundled locally via `@fontsource-variable/inter` and Noto Sans Devanagari.
- **Confirmation-First Evidence Architecture:** `CONFIRM` payloads carry server-issued proposal IDs and HMAC tags only; corrections require explicit two-step staging followed by confirmation.
- **3D Doctor & Consultation Room:** Rigged adult doctor character (`doctor_primary.glb` + LOD1/LOD2), facial morph targets, skeletal animations driven deterministically by backend events, bounded camera presets, adaptive quality tiers (`AUTO`, `HIGH`, `BALANCED`, `LOW`, `2D_FALLBACK`), and accessible 2D fallback (`doctor_fallback_portrait.svg`).

## Local Development Commands
```powershell
# Run from the repository root (one-command local core launch)
.\Start-SympAkin.bat

# Run strict TypeScript check, ESLint, Vitest unit tests, & production build
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

## Research Prototype Disclosure
SympAkin is an adaptive medical assessment research prototype only. It is **not** a licensed physician, **not** cleared for clinical diagnosis, and **not** intended for medical emergencies.
