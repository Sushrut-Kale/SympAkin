# Known Limitations (V8.1 RC1)

1. Hindi (31.08% WER) & Marathi (51.86% WER) ASR disabled by default; typed fallback active.
2. `IndicXlit` fairseq checkpoint unavailable natively on Windows (`Aksharantar`+fuzzy hybrid active).
3. `MODEL_DERIVED_DURATION` alignment not independently acoustically verified.
4. Native DLL raw sockets outside Python offline hooks.
5. Zero authentic medical patient speech or human clinical review (`GATE_57/58/59`).
