# NLP DATA CLEANING & DEDUPLICATION REPORT

Cleaner Implementation: [cleaning_and_privacy.py](../../nlp/preprocessing/cleaning_and_privacy.py)

- **Normalization Applied:** Unicode `NFC`, HTML entity unescape + tag stripping, curly quote standardization preserving contractions (`don't`, `didn't`), whitespace collapsing while preserving numeric values, clinical units, and negation words.
- **Cleaning & Deduplication Counts:**
  - Permitted dialogue turns inspected: `934,469` -> **`9,202` empty/corrupt turns rejected**, **`925,267` valid cleaned turns preserved**, **`415,294` duplicate turn texts** flagged by SHA256 (`is_duplicate_text`), and both `raw_text` and `cleaned_text` maintained for lineage.
  - Zero character-span alignment mismatches in `ner_gold.jsonl` or `ner_weak.jsonl` (`0` schema errors).
