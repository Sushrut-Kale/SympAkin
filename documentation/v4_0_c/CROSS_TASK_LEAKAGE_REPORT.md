# Cross-Task Leakage Report

- MedMentions vs NCBI Disease shared PMIDs: `0`.
- Filtered weak NER documents strictly locked to `split='train'` (`4,988` docs; `1,835` non-train weak docs excluded).
- `clinical_context_remediated_v4_0_c.jsonl` (`3,028` docs) and `clinical_attribute_remediated_v4_0_c.jsonl` (`890` docs) aligned cleanly by `conversation_id` to remediated dialogue splits so zero `evaluation` conversations enter context training.
