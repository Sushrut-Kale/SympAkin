# NER Dataset Preparation Report

- Tokenizer subword alignment (`nlp/training/datasets/ner_dataset.py`) uses exact Hugging Face `offset_mapping` longest-first non-overlapping projection (`max_length=256`, `stride=64`, `-100` on special/padding tokens) and probability averaging across overlapping chunks before BIO decoding (`spans_from_bio`).
- Best run dataset: `8,376` train docs (`10,896` chunks), `890` val docs (`1,575` chunks), `280` cal chunks.
