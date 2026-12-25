# UNKNOWN & UNCERTAIN Answer Handling Report

- Expressions `"I don't know"`, `"I dont know"`, `"I do not know"`, `"I cannot remember"`, `"I haven't checked"`, `"I can't tell"`, `"I have no idea"`, and `"Skip this question"` classify deterministically as `SKIP_QUESTION` -> `UNKNOWN` when an active question is pending, while `"Not sure"`, `"I'm unsure"`, `"Maybe"` map to `UNCERTAIN`.
- In both cases, `ConversationEngine` clears `pending_question`, records `skipped_questions` + `progress_guard` history without ever converting to `ABSENT` (`unknown_converted_to_absent=0`), and advances EIG to a distinct next question.
