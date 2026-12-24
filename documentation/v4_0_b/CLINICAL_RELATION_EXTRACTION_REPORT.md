# CLINICAL RELATION EXTRACTION REPORT

- **Clause-Boundary Binding:** Uses conjunction & punctuation clause IDs (`and`, `but`, `while`, `;`, `.`) with distance penalty (`+500`) across clause edges and entity-type compatibility checks.
- **Verified Isolation (`attribute_relation_isolation_passed = True`):** In `"I have had a headache for three days and a cough since yesterday."`, `"for three days"` attaches strictly to `headache` and `"since yesterday"` attaches strictly to `cough` (`test_attributes_relations_ambiguity_and_answer_parsing`).
