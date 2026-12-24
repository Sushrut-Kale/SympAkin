# RULE-BASED MEDICAL NER REPORT

Module: [ner_engine.py](../../nlp/entity_recognition/ner_engine.py)

- **Architecture:** Word-boundary Aho-Corasick trie + targeted lay clinical regex patterns (`left shoulder hurts`, `everything is spinning`, `nose is blocked`, `allergic to X`, `temperature is 102°F`) + conservative spell recovery + conflict span resolution.
- **Validation Literature Performance (Permitted Development Splits Only — `0` Eval Exposure):**
  - `MedMentions validation` (`n=250`): Improved from Baseline A (`F1 = 0.0318`) -> Hybrid V4.0-B (`precision = 0.0947`, `recall = 0.1321`, `micro_f1 = 0.1103`, `relaxed_f1 = 0.1373`, `ANATOMY F1 = 0.2764`).
  - `NCBI Disease validation` (`n=100`): Trie `micro_f1 = 0.2822` (`relaxed_f1 = 0.6448`), Hybrid V4.0-B `precision = 0.5066`, `micro_f1 = 0.281`, `relaxed_f1 = 0.4555`.
- **Documented Reality:** Pure dictionary/pattern rules achieve strong precision on controlled patient phrases (Demonstrations 1–20) but low recall (`~0.13–0.22`) on unseen complex biomedical compound phrases in PubMed abstracts, justifying V4.0-C transformer NER. `ALLERGY` & `RISK_FACTOR` carry explicit pattern hooks only (`0` gold spans locally).
