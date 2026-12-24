# Dialogue Understanding Model Integration Report
- Combines deterministic `parse_structured_answer` with calibrated `dialogue_answer` DistilBERT (`T=0.3`), catching skips (`UNKNOWN`), corrections, contradiction checks (`CLARIFICATION_REQUIRED`), and additional co-mentioned symptoms (`No, but coughing...`).
