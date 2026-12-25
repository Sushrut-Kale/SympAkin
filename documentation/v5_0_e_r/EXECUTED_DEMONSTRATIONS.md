# Executed End-to-End Demonstrations (30 Required Cases)

Generated strictly from live execution of `TestClient`, `AssessmentService`, `ReasoningCoordinator`, and `ConversationEngine`:

| Demo ID | Measured Execution Output |
|---|---|
| `01_immutable_confirm` | `{"code": 200}` |
| `02_reject_polarity_override` | `{"code": 422}` |
| `03_reject_eid_override` | `{"code": 422}` |
| `04_reject_cat_override` | `{"code": 422}` |
| `05_correct_staged_proposal` | `{"code": 200, "staged": true}` |
| `06_confirm_corrected_proposal` | `{"code": 200}` |
| `07_expired_rejected` | `{"code": 422}` |
| `08_cross_session_rejected` | `{"code": 422}` |
| `09_atomic_batch_rejected` | `{"code": 422}` |
| `10_idempotent_retry` | `{"replay": true}` |
| `11_stale_revision_409` | `{"code": 409}` |
| `12_unknown_binary_answer` | `{"ds": "AWAITING_MEDICAL_ANSWER", "q_changed": true}` |
| `13_uncertain_answer` | `{"ds": "AWAITING_MEDICAL_ANSWER"}` |
| `14_rejected_initial_recovery` | `{"ds": "AWAITING_CLARIFICATION", "clar": true}` |
| `15_unsupported_symptom_recovery` | `{"ds": "AWAITING_CLARIFICATION", "clar": true}` |
| `16_bounded_clarification_abstain` | `{"ds": "AWAITING_CLARIFICATION"}` |
| `17_conversation_completion` | `{"ds": "SESSION_TERMINATED"}` |
| `18_emergency_before_confirm` | `{"ds": "ESCALATION_REQUIRED"}` |
| `19_emergency_worker_down` | `{"escalated": true}` |
| `20_secondary_engine_timeout` | `{"status": "TIMED_OUT"}` |
| `21_late_result_isolated` | `{"late_discarded": 1}` |
| `22_association_bridge_projection` | `{"status": "EXECUTED"}` |
| `23_ambiguous_mapping_abstain` | `{"abstained": true}` |
| `24_parent_child_isolated` | `{"rej_mixed_nb": 1}` |
| `25_license_isolation` | `{"kg_status": "INELIGIBLE_LICENSE"}` |
| `26_score_semantics_preserved` | `{"assoc_score_type": "ASSOCIATION_RELEVANCE_SCORE"}` |
| `27_database_restart_recovery` | `{"restored_state_rev_match": true, "idempotent_retry_after_restart": true, "sqlite_integrity_ok": true}` |
| `28_concurrent_session_isolation` | `{"status_cross_get": 403}` |
| `29_offline_assessment` | `{"offline_policy": true}` |
| `30_research_summary_limitations` | `{"limitations_count": 1}` |
