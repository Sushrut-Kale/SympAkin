# Medical Integrity Regression Report

- Presentation layer (`DoctorCharacter`, `behaviorPlanner`, `facialMixer`, `coarticulationEngine`, `VoicePlaybackBar`, `numericalSafety`) holds **zero** write paths to backend evidence ledgers, posterior probabilities, session revisions, or safety rules.
- All proposals remain unconfirmed until explicit backend `POST /api/v1/assessment/{sid}/evidence-confirm`.
- Backend/ML/dataset/NLP regression suite: `134/134` PASS; CUDA NLP suite: `7/7` PASS.
