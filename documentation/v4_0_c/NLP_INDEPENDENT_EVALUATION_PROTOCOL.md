# V4.0-E Independent Evaluation Protocol

- Held-out partitions reserved strictly untouched: `ner_gold_remediated` `evaluation` (`745` docs), `semantic_pairs_remediated` `evaluation` (`8,658` pairs), `english_dialogue_turns_remediated` `evaluation` (`4,178` turns), and `v4_0_b_improved_weak_validation.jsonl`.
- V4.0-E evaluator must run single-pass frozen inference (zero further threshold or checkpoint adjustment), compute confidence intervals across exact span NER, hard-negative FPR, and end-to-end hybrid rule+neural vs V4.0-B baseline.
