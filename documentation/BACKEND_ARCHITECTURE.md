# BACKEND ARCHITECTURE & STATE MACHINE

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> SAFETY_SCREENING
    SAFETY_SCREENING --> ESCALATION_REQUIRED
    SAFETY_SCREENING --> UNSUPPORTED_PRESENTATION
    SAFETY_SCREENING --> QUESTION_PENDING
    QUESTION_PENDING --> PROCESSING_ANSWER
    PROCESSING_ANSWER --> SAFETY_SCREENING
    SAFETY_SCREENING --> ASSESSMENT_COMPLETE
    SAFETY_SCREENING --> INSUFFICIENT_EVIDENCE
    QUESTION_PENDING --> ASSESSMENT_COMPLETE: User Finish
    QUESTION_PENDING --> EXPIRED: TTL Elapsed
```

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI Middleware
    participant Service as AssessmentService
    participant Safety as SafetyScreener
    participant DB as SQLite WAL
    Client->>API: POST /api/v1/assessment/start
    API->>Service: start_assessment(age, sex, chief_complaint)
    Service->>Safety: screen(free_text, observed_answers)
    Safety-->>Service: CLEAR / ESCALATION_REQUIRED
    Service->>DB: BEGIN IMMEDIATE -> INSERT session + token_hash
    Service-->>Client: session_id + session_token + first EIG question
```
