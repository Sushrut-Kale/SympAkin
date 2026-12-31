# SympAkin V9.1.0 — Clinical Limitations & External Blockers Register

## External Clinical Blockers (Cannot Be Closed by Software Tests)

1. **GATE_57**: `0/750` licensed clinician NLP reviews completed.
2. **GATE_58**: Four emergency red-flag rules (`RF_*`) awaiting licensed clinician sign-off (`REQUIRES_CLINICIAN_REVIEW`).
3. **GATE_59**: No prospective clinical evaluation performed.

## Additional Documented Research Limitations

- No authentic clinical patient speech evaluation (Whisper ASR evaluated on synthetic/benchmark audio only).
- Missing human medical translation review for Hindi and Marathi.
- Missing native-speaker clinical TTS quality review.
- Missing independent human visual QA for all anatomical/clinical renderings.
- DDXPlus priors reflect a synthetic Canadian benchmark (49 pathologies), not general clinical epidemiology.
- Knowledge graph / association relevance scores are NOT probabilistic diagnoses.
