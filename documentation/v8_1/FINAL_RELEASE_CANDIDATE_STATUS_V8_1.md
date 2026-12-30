# SympAkin V8.1 Release Candidate Status (`SYMPAKIN_FULL_SYSTEM_V8_1_RC1`)
- **Classification:** `V8.1 RESTRICTED RESEARCH RELEASE CANDIDATE ENGINEERING QUALIFIED FOR V9.0 PACKAGING`
- **Engineering Gates:** **25/25 PASS**, **0/25 FAIL**
- **Historical External Clinical Blockers:** **3 BLOCKED** (`GATE_57`, `GATE_58`, `GATE_59`)
- **Marathi TTS Remediation:** Q8 default + `intra_threads=6` + `ORT_SEQUENTIAL` + pre-warm -> contention `p50=1434.28 ms` (`0` timeouts).
- **Live English ASR:** `openai/whisper-large-v3-turbo` (`float16`, `p50=325.83 ms`, V8.0 locked `5.04%` WER); HI/MR disabled by default.
- **3,600s Continuous Hardware Workload:** `3600.8s`, `1386 cycles`, `api_errors=0`, `tts_timeouts=0`, `pass=True`.
- **900s Low-Resource Workload:** `902.1s`, `287 MR TTS calls`, `timeouts=0`, `pass=True`.
- **Prototype Notice:** Research prototype only — NOT clinically validated.
