# V4.0-E Independent Evaluation Handoff
- Frozen release manifest: `documentation/v4_0_d/HYBRID_NLP_RELEASE_MANIFEST.json`.
- Reserved locked test partitions (`ner_gold_remediated` `evaluation=745`, `semantic_pairs` `evaluation=8,658`, `dialogue` `evaluation=4,178`, DDXPlus `test=134,529`) remain 100% untouched for single-pass V4.0-E independent evaluation.
- Run V4.0-E under strict offline socket guard comparing V4.0-B, V4.0-C, and V4.0-D without post-hoc threshold tuning.
