# Medical Safety Integration Report
- Early raw-text inspection + post-mapping structured inspection via V3.1 `SafetyScreener`; NLP abstention, uncertain linking, or degraded worker mode never suppresses emergency escalation (`start-nl` crushing chest pain -> `ESCALATION_REQUIRED`). Fail-closed on unavailable safety subsystem.
