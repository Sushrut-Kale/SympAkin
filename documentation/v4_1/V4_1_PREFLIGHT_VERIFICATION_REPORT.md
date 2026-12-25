# V4.1 Preflight Verification Report
- Removed `confirmation_mode` bypass from API schemas & routes and blocked internal overrides.
- Converted `BackendNLPAdapter.apply_answer_turn` to strict confirmation-first proposal staging.
- Verified `abdominal pain` / `stomach pain` (`HP:0002027`) -> `E_55="V_187"` (belly) + companion `E_53=PRESENT` in `ddxplus_metadata.json` (`E_55@V_187=True`).
- Verified `20/20` preserved V4.0-D behavior files in `v4_0_d_baseline_snapshot` and both NER CI errata (`V4.0-C Micro CI [0.5825, 0.6138]`, `V4.0-D Micro CI [0.5491, 0.5816]` from saved `ner_evaluation_predictions.jsonl`).
