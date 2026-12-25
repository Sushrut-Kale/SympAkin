# Negation Scope & Punctuation Boundary Repair
- Fixed `PRE_NEG_RE` scope crossing commas onto post-positive / inline clauses in `nlp/context/context_resolver.py` (`_neg_cues_in_scope`) while keeping coordinated negative lists (`"No fever, cough, or headache."` -> all `ABSENT`).
- Fixed `AhoCorasickTokenMatcher.search_all` in `nlp/entity_recognition/trie_matcher.py` to reset across `[,.;!?()\[\]\n]` so `'cough, headache'` never merges across commas.
- **Verification (`SYNTHETIC`):** Context suite `18/18`; Pipeline suite `5/5`.
