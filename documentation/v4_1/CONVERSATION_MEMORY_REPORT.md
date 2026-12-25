# Bounded Short-Term & Session Memory Report
`nlp/conversation/conversation_memory.py` retains `recent_turns[-8:]` with SHA256 hashes and redacted previews by default (`log_raw_patient_text: false`), tracks active symptom anchors cleanly, and isolates memory strictly per `session_id` + token.
