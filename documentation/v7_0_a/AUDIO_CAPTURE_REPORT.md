# Browser Audio Capture & Permission Safety Report
- Implemented in `frontend/src/features/voice/audioCapture.ts`.
- Microphone stays `NOT_REQUESTED` on mount; recording requires an explicit click on `voice-mic-btn`.
- Encodes 16 kHz mono PCM16 WAV cleanly in memory via `AudioContext`, enforces 60 s duration cap and 10 MB upload cap, and handles `NotAllowedError` / missing device cleanly while leaving typed `symptom-nl-input` enabled.
