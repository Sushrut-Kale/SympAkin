# Two-Step Explicit Correction Workflow Report

- Corrections MUST use `action="CORRECT"` referencing an existing `proposal_id` or already-referenced session `evidence_id` (`CS28` rejects unproposed `evidence_id` substitution with `422`).
- `CORRECT` marks any superseded prior proposal `SUPERSEDED_BY_CORRECTION`, stages a brand-new server-owned proposal (`is_correction_proposal=True`), returns `correction_confirmation_required=True` with **`0` premature commits** (`CS37`), and updates `observed_answers` / recomputes posteriors strictly after explicit `CONFIRM` / `CONFIRM_ALL` on the new `proposal_id` (`CS39`).
- Structured answers to explicitly presented EIG questions continue through `/assessment/{id}/answer` (`is_correction=True` for revisions) rather than NL `CORRECT`.
