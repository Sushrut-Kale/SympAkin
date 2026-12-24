# Known Limitations (V4.0-C)

1. No independently human-annotated English patient-dialogue NER, negation, or clinical attribute corpus exists locally; Gold NER is biomedical literature (MedMentions + NCBI Disease), while context/answer classifiers use weak supervision.
2. Zero gold `ALLERGY` and `RISK_FACTOR` spans; 7 core BIO entity classes are supported.
3. 750 redacted patient review records remain `PENDING_HUMAN_REVIEW`.
4. Clinician validation of emergency red-flag rules and clinical safety escalation remains pending.
5. V4.0-C models are language-understanding components only; hybrid integration into V4.0-D and independent V4.0-E evaluation are not yet executed.
