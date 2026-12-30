# Local Phonemization Implementation Report

- **Kokoro path:** Uses Kokoro-82M's embedded Misaki / eSpeak-NG phonemizer during `Kokoro.create_timed(...)`, producing IPA tokens paired with exact model-emitted frame durations.
- **Piper path:** `voice/phonemes/phonemizer.py` invokes `PiperVoice.phonemize(norm)` (local eSpeak-NG, **GPL-3.0**) to extract IPA tokens cleanly, stripping bare suprasegmentals while preserving word and clause pauses.
- **Deterministic fallback:** Rule-based grapheme-to-phoneme fallback exists strictly if eSpeak-NG fails, explicitly tagged `rule_fallback`.
