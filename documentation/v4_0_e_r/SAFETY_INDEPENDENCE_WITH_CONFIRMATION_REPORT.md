# Safety Independence Under Confirmation-First
- `AssessmentService.start_assessment_nl` and `submit_answer_nl` invoke `SafetyScreener.screen(...)` over raw free text AND uncommitted `proposed_safety_map` BEFORE patient confirmation.
- Verified `ESCALATION_REQUIRED` triggers immediately on chest-pain + dyspnea while `observed_evidence_count == 0`.
