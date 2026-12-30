# Offline Runtime Verification Report

- **Browser external HTTP/HTTPS requests during live E2E:** `0`
- **Sandboxed child workers:** `['nlp_worker_venv_nlp', 'voice_worker_venv_voice']` (socket.connect + socket.getaddrinfo blocking all non-loopback hosts)
- **NLP worker blocked outbound attempts:** `[]`
- **Voice worker blocked outbound attempts (Whisper + Kokoro `create_timed` + Piper eSpeak-NG):** `[]`
- **Kokoro status:** `MEASURED_EXACT` (`30` visemes)
- **Piper status:** `ALIGNED_APPROXIMATE` (`espeak_ng_piper`, `28` visemes)
- **Overall `offline_verified`:** **`True`**
- **Limitation:** Python-level socket/DNS hook; does not intercept OS-level firewall/native DLL raw sockets beyond standard Python/library paths.
