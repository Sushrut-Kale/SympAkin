# Hybrid Medical NER Report (890 Validation Docs)
| Engine | Precision | Recall | Micro F1 | Relaxed F1 | Macro F1 | SYMPTOM F1 |
|---|---:|---:|---:|---:|---:|---:|
| V4.0-B Rules | 0.1225 | 0.1126 | 0.1173 | 0.1459 | 0.0919 | 0.0348 |
| V4.0-C BiomedBERT | 0.6236 | 0.6038 | 0.6135 | 0.7278 | 0.5093 | 0.5754 |
| V4.0-D Hybrid | 0.6168 | 0.5587 | 0.5863 | 0.6912 | 0.4637 | 0.3319 |

- Live worker 10-doc RPC check: `81` entities in `66.51 ms/doc`.
