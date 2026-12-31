# SympAkin V9.1.0 — Verified Literature Review Matrix

| Ref ID | Authors (Year) | Method / System | Dataset / Domain | Key Findings | Limitations | Relationship to SympAkin |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REF_01 | Fansi Tchango et al. (2022) | DDXPlus Benchmark | 1.3M synthetic patients, 49 pathologies | Enables reproducible differential diagnosis & adaptive questioning | Synthetic Canadian priors; not real EHR | Core dataset & split basis for V3.1 Bayesian/EIG |
| REF_02 | Shannon (1948) | Information Theory | Mathematical communication | Defines entropy $H$ and mutual information | Assumes known distributions | Foundation for EIG question selection |
| REF_03 | Guo et al. (2017) | Temperature Scaling | Neural calibration | Single scalar $T$ reduces ECE without changing argmax | Post-hoc calibration only | Used in V3.1 (`T = 1.0073`) |
| REF_04 | Gu et al. (2021) | BiomedBERT | PubMed full-text | Domain pretraining improves biomedical NER | English-only | Backbone for V4.0-C NER |
| REF_05 | Xiao et al. (2023) | BGE Embeddings | Retrieval corpora | Strong dense semantic retrieval | Requires local index | Terminology candidate retrieval |
| REF_06 | Radford et al. (2022) | Whisper ASR | 680k hrs multilingual audio | Robust zero-shot English ASR | Higher WER on accented/noisy clinical speech | Offline English ASR (HI/MR restricted) |
| REF_07 | Gala et al. (2023) | IndicTrans2 | 22 Scheduled Indian languages | High-quality offline Indic translation | Unreviewed for clinical terminology | Offline EN↔HI/MR translation |
| REF_08 | Madhani et al. (2022) | Aksharantar | Indic transliteration | Romanized-to-Devanagari conversion | Ambiguity on informal spellings | Restricted Romanized HI/MR support |
| REF_09 | Mitsuhashi et al. (2009) | BodyParts3D | Anatomical 3D concepts | Standardized 3D organ/skeletal meshes | Share-alike CC-BY-SA-2.1-JP | Interactive 3D anatomy viewer |
| REF_10 | Chapman et al. (2001) | NegEx | Clinical narratives | Rule-based negation detection | Brittle on complex syntax | Conceptual basis for assertion rules |
