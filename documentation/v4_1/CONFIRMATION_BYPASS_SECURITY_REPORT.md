# Confirmation Bypass Prevention Report
- `StartNLAssessmentRequest` & `SubmitNLAnswerRequest` use `ConfigDict(extra='forbid')` and reject `confirmation_mode` with HTTP `422`.
- `AssessmentService` raises `ValidationInputError` on any non-`confirm_first` invocation.
- `BackendNLPAdapter.apply_answer_turn` delegates strictly to `submit_answer_nl` (0 direct `submit_answer` auto-commits).
- Replay/stale/expired proposal confirmations fail closed (HTTP 409 / 422).
