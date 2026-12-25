# Executed 20 Multi-Turn Demonstration Transcripts
All 20 scenarios executed cleanly via `ConversationEngine` / CLI (`artifacts/conversation_v4_1/transcripts/executed_20_transcripts.json`).

### 01_straightforward (final_state=SESSION_TERMINATED)
- Turn: `I have a fever.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 02_multi_symptom (final_state=SESSION_TERMINATED)
- Turn: `I have a fever, dry cough, and nausea.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/summary` -> `SUMMARY`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 03_negated (final_state=SESSION_TERMINATED)
- Turn: `fever without cough, headache present` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 04_ambiguous_dizziness (final_state=SESSION_TERMINATED)
- Turn: `I feel dizzy.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `Other / Not sure` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 05_anatomical_localization (final_state=SESSION_TERMINATED)
- Turn: `I have abdominal pain.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 06_duration_correction (final_state=SESSION_TERMINATED)
- Turn: `Headache for two days.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `I meant two weeks, not two days.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 07_severity_correction (final_state=SESSION_TERMINATED)
- Turn: `Severe headache.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `Actually it is mild, not severe.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 08_additional_during_answer (final_state=SESSION_TERMINATED)
- Turn: `I have a fever.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `No, but I have diarrhea.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 09_family_history (final_state=SESSION_TERMINATED)
- Turn: `My mother has asthma, and I have a cough.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 10_historical_symptom (final_state=SESSION_TERMINATED)
- Turn: `I had a bad cough last week, but it went away completely.` -> `AWAITING_INITIAL_COMPLAINT`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 11_uncertain_symptom (final_state=SESSION_TERMINATED)
- Turn: `Maybe a mild fever, I am not sure.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 12_contradictory_evidence (final_state=SESSION_TERMINATED)
- Turn: `I have a fever.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `No fever.` -> `RESOLVING_CONTRADICTION`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 13_question_explanation (final_state=SESSION_TERMINATED)
- Turn: `I have headache.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `Why are you asking this?` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 14_skipped_question (final_state=SESSION_TERMINATED)
- Turn: `I have headache.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `I prefer not to answer that.` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 15_unsupported_symptom (final_state=SESSION_TERMINATED)
- Turn: `My fingernails feel brittle and yellowed and I have fever.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 16_emergency_interruption (final_state=ESCALATION_REQUIRED)
- Turn: `I have mild cough.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `Crushing chest pain and unable to breathe.` -> `ESCALATION_REQUIRED`
### 17_pause_and_resume (final_state=SESSION_TERMINATED)
- Turn: `I have a fever.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `/pause` -> `ASSESSMENT_PAUSED`
- Turn: `/resume` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 18_worker_degraded_fallback (final_state=SESSION_TERMINATED)
- Turn: `I have fever and cough.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 19_insufficient_information (final_state=SESSION_TERMINATED)
- Turn: `Hello` -> `AWAITING_INITIAL_COMPLAINT`
- Turn: `The weather is sunny.` -> `AWAITING_INITIAL_COMPLAINT`
- Turn: `/finish` -> `SESSION_TERMINATED`
### 20_assessment_completion (final_state=SESSION_TERMINATED)
- Turn: `I have fever and cough.` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `no` -> `AWAITING_EVIDENCE_CONFIRMATION`
- Turn: `confirm all` -> `AWAITING_MEDICAL_ANSWER`
- Turn: `/finish` -> `SESSION_TERMINATED`
