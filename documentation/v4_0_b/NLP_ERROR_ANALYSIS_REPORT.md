# NLP ERROR ANALYSIS & FIXES EXECUTED DURING V4.0-B

Three concrete defects surfaced during demonstration & baseline inspection and were repaired before final freeze:
1. **Compound Unknown Parsing Defect (`"I don't know."`):** `NO_RE` matched `"I don't"` ahead of `UNKNOWN_RE`. Fixed with negative lookahead `(?!\s+know)`.
2. **Stopword Fuzzy Miscorrection (`"should"` -> `"shoulder"`):** Added common English modals/adverbs to `PROTECTED_WORDS` in `spelling_corrector.py`.
3. **Severity-Qualified Concept Mapping & Multi-ID Tie-Breaking:** Updated `linker.py` source tie-breaker (`curated_core` priority) and added severity-modifier stripping in `evidence_mapper.py` (`"severe headache" -> E_53`).
4. **Affirmative Answer Correction (`"Actually, I do have a fever"`):** Updated `answer_parser.py` to parse affirmative correction clauses cleanly -> verified identical downstream V3.1 posterior (`ICD10CM:J069`).
- **Remaining Rule Limitation:** Long compositional PubMed disease noun phrases in `MedMentions`/`NCBI` cannot be segmented accurately without contextual token encoders (V4.0-C scope).
