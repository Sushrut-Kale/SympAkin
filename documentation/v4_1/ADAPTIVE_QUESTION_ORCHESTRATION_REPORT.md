# Adaptive Question Orchestration Report
`question_orchestrator.py` delegates scoring to `AssessmentService` EIG over confirmed evidence only, masks `skipped_questions` and `asked_questions` (`repeated_question_rate=0.0`), and achieves `0.6` next-question parity with manual EIG.
