# Voice & Digital Human Animation Architecture

## Actual Active Speech Models (Discrepancy #1 Resolved in 9.2.0)
- **English ASR**: Local `openai/whisper-large-v3-turbo` (`1.51 GiB`, MIT) on CUDA (CPU fallback). Verified on a `2.496 s` synthetic clip in `1.44 s`. Always produces an **editable Stage-A transcript** before submission.
- **Hindi & Marathi ASR**: **Disabled by default** (`HTTP 422 VOICE_LANGUAGE_RESTRICTED`) — exceeds the 20% WER research gate.
- **English & Hindi TTS**: Local `kokoro_v1_0_onnx` (`am_*`/`bm_*`/`af_*`/`bf_*` for EN, `hm_*`/`hf_*` for HI).
- **Marathi TTS**: Local **Bol TTS Marathi Q8 ONNX** (`bol_tts_marathi_onnx/onnx/model_q8.onnx`, `mm_vivek`/`mf_asha`). Fixed in `9.2.0` (`voice/workers/voice_worker_server.py`) so `language="mr"` explicitly routes to `MarathiBolTtsEngine` (or fails explicitly if missing) instead of silently falling back to English Kokoro, and every response now includes `language`.

## Lip Sync & Doctor Rig
- `doctor_primary.glb` (`8.52 MB`): **163 joints**, **13 meshes**, **18 materials**, **17 animation clips** (`2,771` quaternion tracks, `0` NaN/Inf values; runtime 4D hemisphere normalization fixes sign flips in 13 clips).
- Audio-driven visemes (`voice-browser.json`): 304 samples, 11 distinct visemes, 0 clock monotonicity violations, clean return to `viseme_sil` weight `0`. Timing uses **`model_emitted_duration`** — not claimed as independently validated exact acoustic alignment.
- Deterministic 9-level `behaviorPlanner` + `DoctorStateMachine` (safety > completed > error > paused > speaking > clarifying > awaiting confirmation > processing > note-taking/asking/explaining/greeting > listening > idle).
