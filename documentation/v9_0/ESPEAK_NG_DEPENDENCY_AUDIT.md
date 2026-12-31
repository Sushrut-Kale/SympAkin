# eSpeak-NG / Phonemizer / Piper-TTS Dependency & License Audit (V9.0)

- **Generated (UTC):** 2026-12-30T23:42:50.308658+00:00
- **Decision:** `SEPARATED_SUBPROCESS_AND_EDITION_B_ISOLATION`

## Runtime Dependency Graph
| Package | Version | Effective License | Used By | Edition A | Edition B |
|---|---|---|---|---|---|
| `espeakng-loader` | 0.2.4 | GPL-3.0 (bundles espeak-ng.dll and espeak-ng-data) | kokoro-onnx, voice/multilingual/tts/marathi_kokoro.py | No (Optional) | Yes |
| `phonemizer` | 3.6.0 | GPL-3.0 | voice/multilingual/tts/marathi_kokoro.py | No (Optional) | Yes |
| `piper-tts` | 1.9.2 | GPL-3.0-or-later | voice/tts/tts_engine.py (PiperTtsEngine fallback) | No (Optional) | Yes |
| `kokoro-onnx` | 0.7.0 | MIT / Apache-2.0 wrapper + Kokoro-82M Apache-2.0 ONNX weights | voice/tts/tts_engine.py (KokoroTtsEngine) | Yes | Yes |

## Distribution Compliance Controls
1. `voice_worker_server.py` runs as a separate OS process over authenticated `127.0.0.1` loopback HTTP, never imported in-process by the FastAPI reasoning backend.
2. Edition A (`Research-Portable` permissive core) excludes `espeakng-loader`, `phonemizer`, and `piper-tts` binaries.
3. Edition B / Full Research Voice Extension ships `GPL-3.0.txt` and `GPL_SOURCE_OFFER.txt` alongside `espeakng-loader`, `phonemizer`, and `piper-tts`.
