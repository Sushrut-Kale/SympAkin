# Pretrained Transformer Selection Matrix

| Candidate | Repo ID | Params | License | Selected Roles |
|---|---|---:|---|---|
| DistilBERT Base Uncased | `distilbert/distilbert-base-uncased` | 66,362,880 | Apache-2.0 | NER Baseline, Clinical Context, Dialogue Answer |
| BiomedBERT Base Uncased | `microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext` | 109,482,240 | MIT | Selected Medical NER Encoder |
| MiniLM L6 v2 | `sentence-transformers/all-MiniLM-L6-v2` | 22,713,216 | Apache-2.0 | Semantic Matching Candidate |
| BGE Small EN v1.5 | `BAAI/bge-small-en-v1.5` | 33,360,000 | MIT | Selected Semantic Encoder & Retrieval Index |
