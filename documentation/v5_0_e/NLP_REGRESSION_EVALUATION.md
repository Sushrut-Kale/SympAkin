# NLP Regression Evaluation (Rule Fallback + Confirmation-First Check)

- **Challenge Cases Passed (direct exact evidence-ID extraction):** `7 / 12`
- **Unconfirmed Auto-Commits Across All 12 Cases:** **`0`** (100% Confirmation-First Policy C enforced)
- **Nuance Finding:** Rule-only fallback (`worker_client=None`) missed multi-word clinical nuances (`family_history` vs `E_53`, `uncertainty` `E_70`, `duration_measurement`), reinforcing why loopback PyTorch hybrid inference is needed when enabled.

| Case | Target | Expected | Extracted | Zero Auto-Commit |
|---|---|---|---|---|
| `negation_scope` | `E_91` | `ABSENT` | `ABSENT` | `True` |
| `comma_separated` | `E_201` | `PRESENT` | `PRESENT` | `True` |
| `positive_recurrence` | `E_53` | `PRESENT` | `PRESENT` | `True` |
| `multiple_subjects` | `E_66` | `PRESENT` | `PRESENT` | `True` |
| `family_history` | `E_53` | `ABSENT` | `None` | `True` |
| `historical_symptom` | `E_91` | `PRESENT` | `None` | `True` |
| `uncertainty` | `E_70` | `UNCERTAIN` | `None` | `True` |
| `ambiguous_symptom` | `E_53` | `PRESENT` | `None` | `True` |
| `anatomical_qualifier` | `E_53` | `PRESENT` | `None` | `True` |
| `duration_measurement` | `E_91` | `PRESENT` | `None` | `True` |
| `historical_incident_neg_cough` | `E_201` | `ABSENT` | `ABSENT` | `True` |
| `historical_incident_hypothetical` | `E_66` | `NOT_PRESENT_OR_CLARIFY` | `None` | `True` |
