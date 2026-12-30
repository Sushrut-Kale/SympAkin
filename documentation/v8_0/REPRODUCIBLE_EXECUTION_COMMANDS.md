# Reproducible Execution Commands (V8.0)

```powershell
S:\SympAkin\scripts\start_sympakin_dev.ps1 -CheckOnly
.\.venv\Scripts\python.exe ml/evaluation/v8_0/historical_audit.py
.\.venv\Scripts\python.exe ml/evaluation/v8_0/independent_multilingual_suite.py
.\.venv\Scripts\python.exe ml/evaluation/v8_0/cross_language_parity_100.py
.\.venv\Scripts\python.exe ml/evaluation/v8_0/evidence_security_matrix.py
.\.venv\Scripts\python.exe ml/evaluation/v8_0/end_to_end_consultation_eval.py
.\.venv\Scripts\python.exe ml/evaluation/v8_0/latency_100_turns.py
.\.venv\Scripts\python.exe ml/evaluation/v8_0/system_hardening_benchmarks.py
.\.venv_mt\Scripts\python.exe ml/evaluation/v8_0/eval_indictrans2_mt.py
.\.venv_voice\Scripts\python.exe ml/evaluation/v8_0/eval_indic_asr_candidates.py
node frontend/e2e/run_v8_0_suite.mjs
```
