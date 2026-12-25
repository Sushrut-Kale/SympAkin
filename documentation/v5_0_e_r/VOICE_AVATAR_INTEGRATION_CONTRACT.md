# Offline Voice & Avatar Integration Contract

- **Offline Rule:** Local ASR & local TTS only; zero external cloud audio APIs (`zero_external_api_calls=True`).
- **Resource Headroom:** CUDA NLP worker currently consumes `1384.0 / 8151.0 MB` VRAM and `2726.12 MB` aggregate process-tree RSS -> size local Whisper/Vosk & TTS within remaining `~6.7 GB` VRAM.
- **Safety & Confirmation Parity:** Low-confidence ASR transcripts or emergency red flags route immediately through independent safety screening and Confirmation-First `pending_proposals`; voice controls support `pause`, `resume`, `repeat`, and `stop` interruption.
