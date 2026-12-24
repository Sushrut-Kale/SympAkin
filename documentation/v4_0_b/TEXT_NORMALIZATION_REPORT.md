# CLINICAL TEXT NORMALIZATION & OFFSET PRESERVATION REPORT

Module: [normalizer.py](../../nlp/preprocessing/normalizer.py)

- **Capabilities:** NFC Unicode normalization, control-character stripping, HTML tag stripping, curly quote normalization, contraction & informal clinical shorthand expansion (`"i hv"` -> `"i have"`, `"dont"` -> `"don't"`, `"w/o"` -> `"without"`, `"sob"` -> `"shortness of breath"`, collapsing 3+ repeated alpha letters `"headaaache"`).
- **Exact Character Alignment:** Maintains per-character `norm_to_orig_start` and `norm_to_orig_end` lookup tuples so every entity span `(ns, ne)` projects cleanly back to exact raw input offsets `raw_text[orig_s:orig_e]`.
- **Clinical Preservation Invariants:** Negation/uncertainty/temporal cues (`no`, `not`, `without`, `never`, `denies`, `maybe`, `previously`), measurements (`102°F`), and laterality (`left-sided`) remain intact (`test_normalization_offset_preservation_and_negation_retention`).
