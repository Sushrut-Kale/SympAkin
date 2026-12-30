# Medical Vocabulary & Critical Case Preservation Report
- Prompt-biased `whisper-small.en` achieved `1.0` medical concept precision and recall (`0.0` critical-term error rate on clean `22` critical pairs, `0.0455` on `15 dB` noisy), `1.0` negation preservation (`44/44`), `1.0` laterality preservation (`53/53`), `0.8571` numeric (`63` cases), and `0.8621` duration preservation (`29` cases).
- Vocabulary extractor NEVER auto-replaces patient words with diagnoses.
