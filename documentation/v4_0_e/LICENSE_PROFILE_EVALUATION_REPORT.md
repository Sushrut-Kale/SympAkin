# License Profile Evaluation Report
| Profile | Eligible NER Engine | Eval NER Micro F1 | Eval SYMPTOM F1 | Retrieval Index | Eval Canonical Top-1 | Research Models Blocked? |
|---|---|---:|---:|---|---:|---|
| **`unrestricted`** | Deterministic Rules | 0.1165 | 0.0339 | `unrestricted` (11,730) | 0.357 | YES (Worker returns 403/PermissionError) |
| **`research_only`** | Hybrid (BiomedBERT + Rules) | 0.5659 | 0.2821 | `research_only` (69,727) | 0.459 | Allowed for research eval only |
