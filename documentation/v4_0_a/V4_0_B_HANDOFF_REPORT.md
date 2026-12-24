# V4.0-B HANDOFF REPORT (DETERMINISTIC & RULE-BASED LOCAL NLP ENGINE)

- **Ready for V4.0-B:** **`YES`** — Frozen corpus `SYMPAKIN_NLP_DATA_V4_0_A` (`117` SHA256-verified files) and V3.1 backend (`91.12%` coverage) provide the complete deterministic data foundation.
- **V4.0-B Immediate Priorities (Without Cloud APIs):**
  1. Build fast local `Trie + RapidFuzz + Consumer Health Lexicon` clinical extractor normalizing lay expressions to DDXPlus `E_*` AND `E_55@V_*` localized pain codes (resolving V3.1 `COMMON_DDXPLUS_ALIASES` coarse pain limitation).
  2. Integrate [labeling_functions.py](../../nlp/annotation/labeling_functions.py) deterministic negation, uncertainty, historical, family-history, hypothetical, and clause-scoped attribute extractors into structured `NLPSymptomObservation` outputs per [NLP_INTEGRATION_CONTRACT.md](../v3_1/NLP_INTEGRATION_CONTRACT.md).
  3. Enforce `extraction_confidence < 0.70` / `ambiguous_terms.parquet` lookup -> `requires_user_clarification=true` routing while continuing verbatim free-text forwarding to `SafetyScreener`.
  4. Evaluate V4.0-B rule engine cleanly against isolated `evaluation/adversarial_challenge/` and `evaluation/ner/gold_unrestricted.jsonl` WITHOUT touching `ddxplus_test` or `ddxplus_validate`.
