# Numerical & Unit Transcription Safety Report

Implemented `frontend/src/features/voice/numericalSafety.ts` and rendered warnings via `data-testid="quantity-safety-review"` inside `VoiceControlsPanel.tsx`.
- Detects: `DURATION`, `TEMPERATURE` (missing `°F`/`°C` flagged), `PAIN_SEVERITY` (missing `0–10` scale flagged), `FREQUENCY`, `VITAL_MEASUREMENT`, `MEDICATION_DOSE`, `RANGE`, and `NUMBER_WORD`.
- Clause-scoped negation detector (`NEGATION_PREFIX_RE`, 36-char lookback bounded by punctuation) preserves negated quantities like `"No fever of 101 F today"`.
- Zero silent text rewriting; Stage-A remains strictly patient-editable and unconfirmed until explicit backend submission + proposal confirmation.
- Verified by Vitest (`frontend/src/tests/v7_0_b_digital_human.test.tsx`).
