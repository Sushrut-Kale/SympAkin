# NEGATION, UNCERTAINTY, EXPERIENCER & TEMPORALITY REPORT

All weak clinical context labels live in [clinical_context_annotations.jsonl](../../nlp/data/standardized/clinical_context_annotations.jsonl) (`3,028` records: `3,008` rule-annotated English patient dialogue turns + `20` isolated synthetic challenge unit seeds explicitly tagged `SYNTHETIC_CHALLENGE_UNIT_NOT_GOLD_TRUTH`).

| Dimension | Category | Verified Span Count |
| --- | --- | --- |
| **Assertion** | `PRESENT` / `ABSENT` / `UNCERTAIN` / `UNKNOWN` | `10,145` / `1,784` / `1,430` / `13` |
| **Temporality** | `CURRENT` / `HISTORICAL` / `HYPOTHETICAL` | `12,946` / `413` / `13` |
| **Experiencer** | `PATIENT` / `FAMILY_MEMBER` / `OTHER_PERSON` | `12,583` / `712` / `77` |

- Covers direct negation, coordinated negation, clause-bounded contrastive negation, double negation, historical resolved symptoms, uncertain hedging, hypothetical questions, patient corrections, and family history without altering downstream 6-value evidence semantics.
