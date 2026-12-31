# SympAkin V9.1.0 — Final UI Route Audit

Verified: `2026-12-31T15:25:22.029793+00:00` against packaged `SympAkin-9.1.0-Research-Portable-Windows`.

| Route | Path | Status | Notes |
| :--- | :--- | :--- | :--- |
| Reception | `/` | PASS | Age/sex/initial complaint, 3D reception preview, clinical disclaimer |
| Consultation Room | `/consultation/:id` | PASS | Digital doctor, adaptive EIG questions, confirmation-first proposals |
| 3D Body Map | `/body-map` | PASS | 66 regions, patient L/R perspective, 2D fallback, BodyParts3D + MakeHuman attribution |
| Assessment Summary | `/assessment/:id` | PASS | Confirmed present/absent/uncertain, safety escalation banner, JSON export |
| Settings | `/settings` | PASS | Graphics tier, language, speech controls |
| Local Privacy | `/privacy` | PASS | Offline-only guarantees, local SQLite retention controls |
| System Status | `/system` | PASS | Displays `v9.1.0`, `ddxplus_bayesian_eig:3.0.0`, `V2_FROZEN_2026_12_24`, diagnostics JSON |

Console/Page Errors observed during full route traversal: **0**.
