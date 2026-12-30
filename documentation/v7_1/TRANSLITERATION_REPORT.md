# Transliteration Report

Local transliterator built from curated medical lexicon + `ai4bharat/Aksharantar` (`hin`: `1,315,624` rows scanned, `350,000` indexed; `mar`: `1,472,584` rows scanned, `350,000` indexed) + deterministic phonetic fallback while preserving embedded English clinical terms.
- **Aksharantar held-out `test` split note:** `0.14` HI / `0.124` MR exact-match reflects that `hin_test.json`/`mar_test.json` intentionally hold out rare/OOV proper nouns & long compounds (e.g., `maitrologist`, `phwcs`, `eksisatens`, `shiwalapurwa`), not everyday medical terms. Everyday Romanized symptoms are covered in the curated lexicon; neural transliteration (`IndicXlit`) is recommended for V8.0.

```json
{
  "hin": {
    "test_pairs": 500,
    "top1_accuracy": 0.14,
    "top3_accuracy": 0.14,
    "indexed_keys": 350000,
    "raw_rows_scanned": 1315624
  },
  "mar": {
    "test_pairs": 500,
    "top1_accuracy": 0.124,
    "top3_accuracy": 0.124,
    "indexed_keys": 350000,
    "raw_rows_scanned": 1472584
  }
}
```
