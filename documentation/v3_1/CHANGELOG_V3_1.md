# CHANGELOG V3.0 -> V3.1

- **[REPAIR DEFECT_001]** Fixed `SafetyScreener` over-broad `E_53 + E_66` trigger using explicit chest-location `E_55` `V_*` codes (`CHEST_PAIN_E55_V_CODES`) and regex negation guard `_keyword_present_unnegated()`.
- **[REPAIR DEFECT_002]** Added `request_hash` conflict checking (`409 IDEMPOTENCY_CONFLICT`) in `SessionRepository` (`SCHEMA_VERSION=2`) and added drift-free `is_correction=True` evidence revision to `SubmitAnswerRequest` & `AssessmentService.submit_answer`.
- **[REPAIR DEFECT_003]** Extended `freeze_v2_snapshot.py` manifest to cover all `67` training, terminology, and metadata dependencies (`+5` previously omitted files), all SHA256-verified.
- **[REPAIR DEFECT_004]** Wrapped DuckDB queries and connections in `KnowledgeGraphRetriever` and `TerminologyResolver` with `RepositoryUnavailableError` (`503`).
- **[REPAIR DEFECT_005]** Added streamed `request.body()` enforcement for `max_body_bytes` (`413`) and wrapped `sqlite3.Error` -> `RepositoryUnavailableError` (`503`).
- **[REPAIR DEFECT_006]** Added `C`/`M` `possible_values` validation (`422 INVALID_INPUT`) on `submit_answer`.
- **[REPAIR DEFECT_007]** Added `rapidfuzz` & `psutil` to `pyproject.toml` and froze `96` packages in `requirements_v3_1.lock.txt`.
- **[REPAIR DEFECT_008]** Added `PAIN_SUBQUESTIONS` prerequisite check (`E_54..E_59` ineligible when `E_53 == ABSENT`) in `eig_policy.py`.
- **[REPAIR DEFECT_009]** Fixed empty-choice guard in `expected_information_gain_multivalue()` returning `0.0` instead of `H(D)`.
- **[HARDENED]** Enforced `DisclosedState.observed_answers` immutability via `MappingProxyType`.
