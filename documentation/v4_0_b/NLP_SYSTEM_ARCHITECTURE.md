# SYMPAKIN V4.0-B OFFLINE RULE-BASED NLP ARCHITECTURE

```text
Raw Patient Text
   ├──► [preprocessing/normalizer.py]           Unicode, HTML clean, informal contractions, EXACT norm->orig char offset map
   ├──► [preprocessing/spelling_corrector.py]   Conservative RapidFuzz correction (protects meds/units/abbrs/modals)
   ├──► [entity_recognition/trie_matcher.py]    Separated unrestricted & research_only Aho-Corasick token Tries
   ├──► [entity_recognition/ner_engine.py]      Trie + Clinical Regex Patterns + Conflict Span Resolver
   ├──► [entity_linking/linker.py]              Exact + BM25 + RapidFuzz + Ambiguity Clarification Resolver
   ├──► [context/context_resolver.py]           Clause-scoped NegEx negation, uncertainty, experiencer, temporality
   ├──► [attributes/attribute_extractor.py]     Duration, onset, severity, freq, laterality, anatomy, measurements + same-clause relations
   ├──► [dialogue/answer_parser.py]             Binary, numerical, categorical/DDXPlus code, correction, & skipped UNKNOWN parser
   ├──► [integration/evidence_mapper.py]        Maps canonical concepts to 223 DDXPlus schemas (keeps UNSUPPORTED isolated)
   ├──► [integration/evidence_validator.py]     Enforces confidence >= 0.70, schema checks, contradiction blocks
   └──► [safety/language_safety_bridge.py]      Forwards CURRENT PATIENT evidence + verbatim text -> V3.1 SafetyScreener
```
