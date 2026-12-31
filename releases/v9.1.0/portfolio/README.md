# SympAkin V9.1.0 — Portfolio Overview

An offline, multilingual, Akinator-inspired adaptive medical symptom assessment research platform integrating Bayesian probabilistic reasoning, Expected Information Gain (EIG), local medical NLP, structured confirmation-first evidence handling, interactive 3D anatomy, and a rigged 3D digital human doctor.

> **Disclaimer:** Controlled local research prototype (`SYMPAKIN_V9_1_0_FINAL_RESEARCH`). Not clinically validated, not a medical device, and not a substitute for professional medical care (`GATE_57`, `GATE_58`, `GATE_59` remain open).

## Technology Stack
- **Backend & Reasoning:** Python 3.13/3.11, FastAPI, Uvicorn (`127.0.0.1` loopback), SQLite WAL, NumPy/SciPy (Frozen V3.1 Bayesian + EIG).
- **Medical NLP & Multilingual:** BiomedBERT NER, BGE semantic retrieval, NegEx-style assertion rules, IndicTrans2, Aksharantar.
- **Offline Speech:** Whisper Large V3 Turbo (EN ASR), Kokoro-82M ONNX (EN/HI TTS), Marathi Bol Q8 ONNX (6 threads).
- **Frontend & 3D:** React 19, TypeScript, Vite, Tailwind CSS, Three.js / React Three Fiber (163-bone rigged doctor + 66-region BodyParts3D/MakeHuman anatomy + 2D fallback).

## Measured Engineering Achievements
- **99.602%** full-info Top-1 / **97.30%** adaptive EIG Top-1 on `134,529` locked DDXPlus synthetic test cases (`ECE = 0.00038`).
- **167/167** Python tests & **41/41** frontend unit tests passing post-cleanup.
- **0** external network connections verified via OS `netstat` across two independent relocation paths (`689/689` SHA-256 checksums).
- **3.128 GB** disk space recovered on `S:` drive after verified archival to `S:/SympAkin-Archive/`.

## Portfolio Contents
- `README.md` — Portfolio overview & stack
- `ONE_PAGE_SUMMARY.md` — Concise executive summary
- `TECHNICAL_CASE_STUDY.md` — Deep-dive engineering case study
- `RESUME_AND_LINKEDIN.md` — Resume bullets, elevator pitch, LinkedIn & GitHub copy
- `screenshots/` — 13 canonical application screenshots
- `SympAkin-Final-Demo.webm` — Continuous packaged demonstration recording (29.5 MB)
