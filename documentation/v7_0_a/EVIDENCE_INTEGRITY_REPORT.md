# Stage-B Evidence Confirmation & Correction Integrity
- Confirmed evidence commits only via explicit `CONFIRM` / `REJECT` / `CORRECT` calls with session revision checks and proposal HMAC verification (`PendingProposalsPanel.tsx`, `ConfirmedObservationsPanel.tsx`). Verified in `test_v7_0_a_voice_api.py` & `VOICE_SCEN_26`.
