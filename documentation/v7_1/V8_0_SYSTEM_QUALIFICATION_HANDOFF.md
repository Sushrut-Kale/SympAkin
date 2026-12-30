# V8.0 System Qualification Handoff (Not Started)

V7.1 stops cleanly per specification. No V8.0 work or disease model retraining started.

## Key Inputs for V8.0
- Language-independent Bayesian/EIG parity verified across EN, HI, MR, HI-EN, MR-EN, HI-Latn, MR-Latn (`max_posterior_delta=0.0`).
- All-Apache-2.0 EN/HI/MR TTS defaults operational offline; RTX 5050 Laptop GPU benchmark verified via Vulkan 1.4.341 (`HIGH=47.3 FPS / 130,490 tris`, `BAL=54.3 FPS / 101,442 tris`, `LOW=53.0 FPS / 40,446 tris`).
- Critical engineering remediations for V8.0: dedicated Indic ASR for Marathi (replacing `whisper-small` `109.0%` WER) and Hindi (`60.0%` WER), isolated `transformers 4.x` worker for `IndicTrans2-200M`, fix Hindi postposition `"पर"` clause-barrier collision, add `"दिल की तेज धड़कन"` variant, tighten `mr-Latn`/`mr-en` `safety_red_flag` (`0.7333`) & `laterality_anatomy` (`0.7000`), fix `bol_tts_marathi_onnx` `model_q8.onnx` `'ref_s'` input mismatch, and evaluate neural transliteration (`IndicXlit`).
- Remaining external prerequisites: `GATE_57` (0/750 clinician reviews), `GATE_58` (4 emergency rules review), `GATE_59` (prospective clinical evaluation), authentic medical patient speech corpus per language (incl. code-mixed), human medical translation review, and independent human visual/linguistic QA.
