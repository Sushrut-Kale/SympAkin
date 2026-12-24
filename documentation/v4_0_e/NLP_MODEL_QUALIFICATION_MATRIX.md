# NLP Model Qualification Matrix (Frozen V4.0-D)
| Capability | Measured Result | Engineering Target | Qualification Status |
|---|---|---|---|
| Data Leakage & Isolation | `0` cross-split overlaps | Zero critical leakage | **PASS** |
| Offline & License Isolation | `0` external calls; `422/403` blocked | Zero external calls / privilege escalation | **PASS** |
| Biomedical Gold NER (n=745) | Micro F1 `0.5659` (V4.0-C `0.5981`) | >= `0.80` | **FAIL (Below Target + Hybrid SYMPTOM Regression)** |
| Canonical Top-1 / Top-5 (n=3,647) | `0.459` / `0.674` | `0.90` / `0.95` | **FAIL (Below Auto-Mapping Target)** |
| Hard-Negative FP (n=1,277 eval) | `0.0963` | < `0.10` | **FAIL (`0.1714`)** |
| Auto-Commit Precision (40 dev) | `0.9474` (`5` comma-negation errors) | >= `0.98` | **FAIL (Mandatory Confirmation-First / Fix Required)** |
| Real Patient Dialogue Gold Eval | `0/750` human reviewed | Human gold validation | **BLOCKED (External Annotation Needed)** |
