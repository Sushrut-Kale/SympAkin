# Preliminary Audio Envelope & Viseme Contract (V7.0-A -> V7.0-B)
- V7.0-A provides `utterance_id`, `duration_seconds`, `sentence_timings`, `envelope_50ms` (normalized RMS amplitude bins), and UI `VisemeFrame` driving preliminary jaw modulation only (`jawWeight = min(0.85, rms * 0.78)`).
- Phoneme-level 24+ blendshape alignment & Hindi/Marathi articulation remain deferred to V7.0-B.
