# Voice & Avatar Integration Contract (Offline-Only Architecture)

- **Permanent Offline Constraint:** Audio ASR (e.g., local Whisper/Vosk), TTS synthesis, and avatar rendering MUST run 100% locally. External cloud speech/LLM APIs are permanently forbidden (`zero_external_api_calls=True`).
- **Text-Turn Parity:** Voice transcripts feed identical Confirmation-First conversation endpoints (`/api/v1/conversation/{id}/message` or `/api/v1/assessment/{id}/answer-nl`) and ALWAYS pass through `pending_proposals` before Bayesian inference.
- **Latency Budget:** NLP extraction + backend turn adds ~`178-225 ms` warm p95 + local GPU VRAM (`1.38 GB / 8.15 GB` already occupied by V4.0-C PyTorch worker when loaded) -> host VRAM sizing must reserve headroom for local ASR/TTS models within the remaining ~`6.7 GB` VRAM or CPU threads.
