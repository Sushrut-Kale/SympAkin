# NLP MODEL RESEARCH & SELECTION MATRIX (POST-V4.0-A PLANNING ONLY)

Evaluated strictly for local offline execution on host hardware (`RTX 5050 8,151 MiB VRAM`, `5.17 GiB free RAM`, Python `3.13`, active WDAC). Zero models trained or downloaded in V4.0-A.

| Candidate Architecture | Params / Domain | License | Local Hardware & WDAC Fit | Patient Language Suitability & Role |
| --- | --- | --- | --- | --- |
| **Deterministic Rule + RapidFuzz + Trie Pipeline (`V4.0-B`)** | 0 params; deterministic lexicons (`57k` symptoms, `167k` CHV/CADEC) | Apache-2.0 / MIT | 100% WDAC-verified; <100 MB RAM; <5 ms CPU inference | Strong baseline for direct lay expressions, exact negation scope, abbreviations, safety screening. |
| **TF-IDF + Linear/LightGBM Scorer** | Lexical/subword n-grams | MIT | 100% WDAC-verified (`lightgbm 4.7.0`, `scipy 1.18.1`) | Fast local candidate reranking & assertion classification fallback if WDAC restricts CUDA `.pyd`s. |
| **`all-MiniLM-L6-v2` / BGE-small (`Sentence Transformers`)** | ~22M–33M params; general colloquial English | Apache-2.0 | Fits easily in 8 GB VRAM (`fp16` <0.5 GB) if Torch CUDA signed under WDAC | Strongest compact candidate for patient colloquial symptom matching paired with CHV/CADEC fine-tuning. |
| **`DistilBERT-base` / `DeBERTa-v3-small`** | 44M–66M params; general English | Apache-2.0 / MIT | Fits in 8 GB VRAM (`batch=16`, `fp16`) | Good trade-off for patient-authored dialogue NER & assertion/negation classification. |
| **`BiomedBERT-base` / `BioBERT` / `ClinicalBERT`** | ~110M params; PubMed / MIMIC-III | Apache-2.0 / MIT | Fits 8 GB VRAM (`batch=8..16`, `fp16`, grad accum) | Best for biomedical/clinical phrasing (`MedMentions`/`NCBI`), weaker on lay slang without patient fine-tuning; benchmark fairly against `DeBERTa-v3-small` & rule baseline. |
| **`spaCy` / `scispaCy` / `medspaCy`** | Statistical + rules | MIT / Apache-2.0 | High Python 3.13 + `nmslib` C++ build + WDAC friction risk | Not recommended unless pre-signed wheels exist cleanly for Python 3.13 on Windows. |
