# SYMPAKIN V3 SYSTEM ARCHITECTURE

Generated: `2026-12-24T13:38:06Z`

```mermaid
flowchart TD
    U["Client / Evaluation Harness"] -->|"POST /api/v1/assessment/start|answer"| API["FastAPI V1 Router + Auth & Rate Limiter"]
    API --> SVC["AssessmentService (Deterministic State Machine)"]
    SVC --> TERM["TerminologyResolver (DDXPlus + Ontology Parquet)"]
    SVC --> INF["Bayesian Log-Space Inference + Temp Scaling"]
    SVC --> EIG["Vectorized EIG Question Selector + Stopping Rules"]
    SVC --> SAF["Independent Fail-Closed SafetyScreener"]
    SVC --> EXP["Log-Odds Explainability Engine"]
    SVC --> KG["Read-Only DuckDB KG & Tier A/B Retriever"]
    SVC --> SES["Transactional SQLite WAL Session Store"]
    KG -.->|"Read-Only Parquet"| DATA["Frozen V2 Snapshot (V2_FROZEN_2026_12_24)"]
```

## Separation of Concerns
- **Analytical Data Layer (Read-Only):** `05_integrated/{unrestricted,research_only,research_ready_core}` queried lazily via DuckDB (`~2-15 ms`).
- **Transactional State Layer:** Dedicated SQLite WAL store (`assessment_sessions`, `session_idempotency`, `schema_migrations`) with optimistic revision concurrency.
- **ML Artifact Boundary:** Checksummed `.npz` arrays (`ddxplus_bayesian_eig_v3`) loaded cleanly without unsafe `pickle` deserialization.
