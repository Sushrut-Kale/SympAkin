# Known Limitations V6.0-C

1. **External Clinical Blockers Preserved (Unchanged):**
   - `GATE_57` **BLOCKED**: `0 / 750` authentic human clinician/reviewer NLP reviews completed.
   - `GATE_58` **BLOCKED**: `4` emergency red-flag rules still require human clinician validation (`REQUIRES_CLINICIAN_REVIEW`).
   - `GATE_59` **BLOCKED**: `0` prospective clinical trials; backend priors remain synthetic/benchmark-only (`DDXPlus`).
2. **Offline Voice & Lip-Sync Scope (`V7.0` Pending):** No ASR/TTS execution in V6.0-C; `MISSING_SPEECH_ARTICULATION_TARGETS` lists `11` remaining viseme targets required for continuous smooth speech synthesis beyond current `jawOpen`, `viseme_aa`, `viseme_oh`, `viseme_ee`, `viseme_sil`.
3. **NLP Worker Cold-Call Latency Fallback:** When the PyTorch CUDA NLP worker occasionally exceeds its 5s inference timeout under contention, `AssessmentService` safely falls back to the offline deterministic rule-based NLP pipeline with visible user disclosure banner (`degraded_mode=true`).
4. **SwiftShader Resource Subprocess Timeout:** Software SwiftShader FPS benchmark succeeded cleanly, while the final post-SwiftShader `sampleSystemResources()` subprocess hook timed out at 15s under CPU load (full simultaneous resource profile measured cleanly in Hardware Vulkan & all 30 sustained-workload cycles).
5. **Minor Visual HUD Overlap:** At `1440px`, the doctor activity status pill slightly touches the upper border of the back-wall clinical frame without obscuring the doctor character or patient controls.
6. **Historical V5.0-E Exception Preserved:** Previous historical discrepancy documentation (`KNOWN_LIMITATIONS_V5_0_E_R.md`) remains preserved unmodified.
