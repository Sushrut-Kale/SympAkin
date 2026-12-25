# Dialogue State Machine (16 States)
Implements all 16 states (`SESSION_INITIALIZED` through `SESSION_TERMINATED`) with strict `LEGAL_DIALOGUE_TRANSITIONS`, terminal locks (`ASSESSMENT_COMPLETE`, `INSUFFICIENT_INFORMATION`, `ESCALATION_REQUIRED`, `SESSION_EXPIRED`, `SESSION_TERMINATED`), and auditable `state_history`.
