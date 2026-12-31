# SympAkin V9.1.0 — Technical Case Study

## 1. Problem & Motivation
Conversational symptom checkers typically depend on cloud LLMs, creating two fundamental engineering flaws: (1) sensitive symptom narratives leave the user's machine, and (2) imperfect NLP extractions can silently corrupt diagnostic state. SympAkin was engineered to prove that an offline, multilingual, multimodal symptom assessment workflow can run locally on consumer hardware with strict evidence governance.

## 2. Key Architectural Decisions
- **Frozen Bayesian + EIG Core vs. End-to-End LLM:** We chose a deterministic, temperature-scaled Bernoulli Naive Bayes model (`T=1.0073`, 49 DDXPlus pathologies) with vectorized Shannon EIG question selection. Why? It guarantees mathematical explainability, sub-millisecond inference, and zero hallucinations.
- **Confirmation-First HMAC Staging:** When BiomedBERT NER achieved `0.5981` micro-F1 on 745 evaluation documents, it confirmed that raw NER cannot be trusted to auto-commit medical facts. Every NLP, Whisper ASR, and 3D body-map extraction stages an HMAC-signed `Pending Proposal` requiring explicit `CONFIRM`, `CORRECT`, or `REJECT` with `expected_revision` (HTTP `409` on stale writes).
- **Isolated Python Workers:** CUDA PyTorch (`BiomedBERT`, `BGE`, `IndicTrans2`), offline speech (`Whisper Large V3 Turbo`, `Kokoro-82M`, `Marathi Bol Q8`), and core FastAPI/ML run in isolated environments (`.venv`, `.venv_nlp`, `.venv_voice`) to respect WDAC and dependency boundaries.
- **Strict Knowledge Graph Isolation:** A `226,782`-node, `1,121,757`-edge Knowledge Graph provides association rankings that are strictly separated from calibrated Bayesian posteriors.

## 3. Performance, Security & Cleanup
- Quantized Marathi Bol TTS to INT8/Q8 with 6 ONNX intra-op threads for responsive local synthesis.
- Enforced `127.0.0.1` loopback binding, `120 req/min` rate limiting, and privacy-safe diagnostics (zero patient text).
- Archived `139` unique historical files to `S:/SympAkin-Archive/` and deleted `1,054` verified duplicates/caches, freeing `3.128 GB` on `S:`.

## 4. Lessons Learned & Limitations
- Preserving historical failures (V8.0 sustained workload failure) and open clinical blockers (`GATE_57`–`GATE_59`) is essential for scientific credibility.
- Under Windows Defender Application Control (WDAC), unsigned `.exe` installers and `ffmpeg.exe` are blocked; delivering a SHA-256-verified portable ZIP (`Start-SympAkin.bat`) and continuous WebM recording is the compliant, honest engineering solution.
