# Privacy & Zero-Leakage Verification Report

- Zero patient records transmitted externally (`parent_outbound_attempts=[]`, `child_outbound=[]`).
- `nlp_worker_server.py` suppresses raw HTTP payload logging; `log_raw_patient_text=False` in `ConversationEngine`; `DELETE` purges session tokens cleanly.
