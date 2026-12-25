# Concurrent Confirmation, Correction & Deletion Verification

- `CS49_concurrent_confirm_vs_correct_race`: observed HTTP outcomes `codes=[200, 409]` (`observed_after=1`, `rev=1->2`, optimistic lock prevented split-brain mutation).
- `CS50_concurrent_confirm_vs_delete`: observed HTTP outcomes `codes=[200, 404]` (session deletion isolated cleanly without partial orphan write).
