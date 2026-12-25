# 5-Way Confirmation & Oracle Simulation Audit

Separates blind confirm-all simulation errors from extraction performance and confirmation security:
1. **Blind Confirm-All (clinical reference):** `precision=1.0`, `recall=0.9`, `spurious=0`
2. **Reference-Aware Oracle (confirms aligned proposals, rejects mismatches):** `proposal_precision=1.0`, `proposal_recall=0.9`, **`confirmed_precision=1.0`**, **`confirmed_recall=0.9`**, `incorrect_commit_rate=0.0`
3. **Structured Manual Input Parity Under Identical Confirmed Evidence:** `25/25` exact (`max_log_posterior_diff < 1e-9`)
4. **Ambiguity-Aware Clarification Trigger (`"severe pain"`):** `True`
5. **Burden:** `mean_confirmation_proposals=2.2`, `mean_clarifications=0.2`, `unsupported_observation_rate=0.0`
