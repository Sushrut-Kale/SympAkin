# Canonical Evidence Ledger Verification

- **Ledger State & Isolation Integrity:** `ledger_states_and_isolation_ok=True`.
- **Confirmed-Only & Missingness Separation:** Pending proposals remain strictly outside inference channels; explicit negative (`ABSENT`) counts are tracked separately from `UNKNOWN`, `UNCERTAIN`, and `NOT_ASKED`.
- **Non-Patient Filtering:** Family history (`FAMILY`) and historical/hypothetical observations are marked non-active for acute disease inference (`NON_CURRENT_OR_NON_PATIENT` rejection reason in `projection_matrix`).
