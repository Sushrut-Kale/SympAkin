# IMPROVED WEAK SUPERVISION AUDIT REPORT

- **Comparison (`MedMentions validation`, `n=250`):** V4.0-B hybrid rule engine (`micro_f1 = 0.1103`, `precision = 0.0947`) improved exact F1 **3.47x** over V4.0-A dictionary rules (`micro_f1 = 0.0318`, `precision = 0.0246`) by filtering generic CHV nouns and restoring `disease_lexicon.parquet`.
- **Patient Turn Preview Export:** Generated `500` versioned validation previews at `nlp/data/annotations/v4_0_b_improved_weak_validation.jsonl` (`sha256 = 56798ec2afebbe582dcdc36e204ac0ceee2355d776573b85efab1a80e2cee274`) without mutating frozen V4.0-A files.
- **Conservative Recommendation:** Because literature-domain exact F1 (`0.1103`) and missing human patient-dialogue truth remain bounded, V4.0-B annotations are labeled `UNREVIEWED` weak candidates, NOT promoted as standalone human-gold training data.
