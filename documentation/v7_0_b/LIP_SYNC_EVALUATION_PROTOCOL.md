# Lip-Sync Evaluation Protocol

Executed via `voice/evaluation/lip_sync_benchmark.py`:
- **Corpus:** `108` distinct clinically grounded utterances across 9 categories (greetings, farewells, repeated bilabials, all 15 viseme targets, medical terms, numbers/units/vitals, abbreviations, questions, rapid transitions, safety escalation).
- **Multi-voice & speed coverage:** `am_michael`, `bm_george`, `af_heart` (Kokoro `MEASURED_EXACT`) at `0.85x`, `1.0x`, `1.2x` + `18` Piper `en_US-ryan-medium` runs (`ALIGNED_APPROXIMATE`).
- **Timing error methodology:** Evaluated `align_piper_acoustic_dp` independently against Kokoro's `create_timed` ground-truth boundaries on 36 matched utterances (`1,912` non-space phoneme onsets).
- **Limitation:** Evaluates synthetic TTS audio alignment consistency, not subjective human lip-reading perception or authentic human patient audio.
