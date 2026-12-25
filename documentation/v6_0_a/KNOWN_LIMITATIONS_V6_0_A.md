# Known Limitations V6.0-A

1. **External Clinical Blockers Unchanged:** `GATE_57` (0/750 authentic human NLP reviews), `GATE_58` (4 emergency red-flag rules awaiting clinician sign-off), and `GATE_59` (0 prospective clinical hospital trials) remain externally blocked.
2. **Headless WebGL Benchmark Context:** Playwright automated browser screenshots & telemetry execute under Chromium `--use-angle=swiftshader` in headless mode; native hardware RTX 5050 FPS runs interactively when opened in desktop Chrome/Edge.
3. **V6.0-B & V7.0 Pending:** Interactive 3D patient anatomy body map (V6.0-B) and local offline ASR/TTS + audio-driven lip synchronization (V7.0) are foundation-ready only and disabled cleanly in V6.0-A.
4. **Historical Snapshot Exception:** `162/163` exact V5.0-E snapshot match (`ml/evaluation/v5_0_e/system_benchmarks_evaluator.py`) preserved with documented exception.
