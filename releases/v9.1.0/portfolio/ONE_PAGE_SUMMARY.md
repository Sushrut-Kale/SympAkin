# SympAkin V9.1.0 — One-Page Project Summary

**Author:** Sushrut Kale | **Role:** End-to-End Systems Architect & ML/Full-Stack Engineer  
**Classification:** Controlled Local Research Application (`SYMPAKIN_V9_1_0_FINAL_RESEARCH`)

## What It Is
SympAkin is a 100% offline, privacy-preserving medical symptom assessment research platform that conducts Akinator-style adaptive questioning using calibrated Bayesian inference and Expected Information Gain (EIG), paired with local English/Hindi/Marathi NLP, offline speech, 3D anatomy, and a digital human doctor.

## Why It Matters
Cloud symptom checkers expose sensitive health narratives to external APIs and risk committing unverified NLP extractions. SympAkin keeps all computation on `127.0.0.1` loopback and enforces a cryptographic **Confirmation-First** gate where every NLP, ASR, or 3D-anatomy extraction must be explicitly confirmed, corrected, or rejected by the user.

## Key Verified Metrics
| Metric | Measured Value |
| :--- | :--- |
| DDXPlus Synthetic Benchmark (134,529 cases) | 99.602% full-info Top-1, 97.30% adaptive Top-1 |
| Post-Cleanup Regression | 167/167 Python tests, 41/41 Vitest, 0 TS/ESLint src errors |
| OS-Level Offline Audit | 0 external connections across 2 relocation paths |
| Portable Relocation | 689/689 SHA-256 verified (Unicode+spaces S: & clean C:) |
| Storage Optimization | 3.128 GB freed on S:; 139 unique files archived |

## Honest Boundaries
- Clinical gates `GATE_57` (0/750 clinician NLP reviews), `GATE_58` (4 red-flag rules), and `GATE_59` (prospective clinical trial) remain open.
- Hindi and Marathi ASR are disabled by default (`403`); Edition A excludes GPL-3.0 eSpeak-NG binaries.
