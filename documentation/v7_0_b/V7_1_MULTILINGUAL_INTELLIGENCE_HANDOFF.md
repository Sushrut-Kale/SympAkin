# V7.1 Multilingual Intelligence Handoff (Prepared — Not Started)

V7.0-B stops cleanly per specification. **No Hindi or Marathi model training or qualification has been started.**

## Ready Interfaces for V7.1
- Versioned `SpeechAnimationTimeline` (`1.0.0`) accepts locale-specific phoneme-to-viseme mappers cleanly alongside the 15 English visemes.
- `voice_worker_server.py` already exposes `multilingual_interface_prepared: ["hi", "mr"]`, `multilingual_qualified: false`.
- Default English doctor stack (`Apache-2.0 Kokoro-82M` + `whisper-small.en` CUDA + geodesic-BFS 60-morph Blender rig) is frozen and reproducible.

## Mandatory Prerequisites Before V7.1 Release Claims
1. Complete licensed Hindi/Marathi ASR & TTS model qualification + native-speaker phoneme-to-viseme mapping.
2. Address remaining external clinical blockers (`GATE_57`, `GATE_58`, `GATE_59`) and acquire authentic consented patient speech benchmarks.
3. Keep all inference 100% local/offline with zero external API dependencies.
