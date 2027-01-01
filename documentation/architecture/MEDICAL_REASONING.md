# Medical Reasoning Architecture

SympAkin maintains strict separation between:
- **Bayesian posterior scores** (`backend/app/inference/math_engine.py`, `backend/cloud_lite/demo_model.py`) — normalized log-space posteriors over confirmed binary/categorical observations with temperature scaling.
- **Association relevance scores** (optional research graph in full checkout only) — **never** merged with Bayesian probabilities.
- **Clinical diagnosis** — **never** claimed by SympAkin.

## Log-Space Update & Expected Information Gain
1. Initialize log posterior from frozen log priors.
2. For each **confirmed** observation only (`PRESENT`/`ABSENT`), add `binary_evidence_log_likelihood(...)`. `UNCERTAIN` and `UNKNOWN` leave the posterior unchanged.
3. Apply temperature scaling `T` and normalize in log space to prevent underflow.
4. Select the next eligible question maximizing `I(q) = H(D|E) - sum_v P(v|E,q) H(D|E,q,v)`.
5. Stop when entropy/EIG/max-question criteria trigger or safety escalation overrides the turn.

Measured 9.1.1rc1 local core micro-latencies (`n = 50`): posterior+entropy **p50 0.037 ms** (p95 0.114 ms), EIG selection **p50 0.227 ms** (p95 0.493 ms).
