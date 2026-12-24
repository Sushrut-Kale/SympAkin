# INDEPENDENT NLP EVALUATION & CHALLENGE COLLECTIONS REPORT

| Evaluation Set | Scope & Annotation Origin | Record Count | Isolation Status |
| --- | --- | --- | --- |
| Gold NER Test (`evaluation/ner/gold_unrestricted.jsonl`) | Official MedMentions FULL + NCBI Disease test splits (`HUMAN_EXPERT_ANNOTATED`) | `979` docs | Isolated from synthetic challenge |
| Gold Entity Linking Test (`evaluation/entity_linking/`) | Human UMLS CUI / MeSH mentions from official test PMIDs | `16,106` mentions | Official test PMIDs |
| Concept-Disjoint Semantic Eval (`evaluation/semantic_matching/`) | Unseen `canonical_concept_id` positive + hard-negative + negative pairs | `6,491` pairs | Disjoint concept IDs |
| Dialogue Context & Answer Eval (`evaluation/dialogue_understanding/`) | Conversation-disjoint held-out English clinical dialogues | `2,627` records | Disjoint conversations |
| Weak Negation / Assertion / Attribute Eval | Conversation-disjoint rule-labeled evaluation slices (`LOCAL_WEAK_SUPERVISION`) | Context `375` / Attr `91` | Explicitly flagged NOT gold human truth |
| Isolated Adversarial Challenge (`evaluation/adversarial_challenge/`) | Curated stress-test linguistic units (`SYNTHETIC_CHALLENGE_UNIT`) | `20` units | Quarantined separately |

**Blocker Documented:** Independent clinician-annotated patient-facing negation/attribute evaluation truth requires credentialed clinical corpora (n2c2/i2b2/ShARe) or external clinician annotation; tracked as an explicit gap.
