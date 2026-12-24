# Independent Medical NER Evaluation (n=745 Gold Biomedical Docs)
> Note: MedMentions & NCBI Disease are biomedical literature abstracts, NOT patient dialogue.

| Engine | Precision | Recall | Micro F1 | Relaxed F1 | Macro F1 | SYMPTOM F1 | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|
| Unrestricted Rules | 0.118 | 0.1151 | 0.1165 | 0.1452 | 0.0906 | 0.0339 | - |
| V4.0-C BiomedBERT | 0.6157 | 0.5815 | 0.5981 | 0.7166 | 0.4779 | 0.5302 | [0.5007, 0.5403] |
| V4.0-D Frozen Hybrid | 0.6028 | 0.5333 | 0.5659 | 0.6771 | 0.4245 | 0.2821 | [0.4758, 0.5152] |

- **Per-Source Breakdown (`research_only` Hybrid vs BiomedBERT):**
  - **MedMentions (n=668)**: BiomedBERT Micro F1=`0.5814` (SYM `0.5302`) vs Frozen Hybrid=`0.5518` (SYM `0.2821`).
  - **NCBI Disease (n=77)**: BiomedBERT DISEASE F1=`0.8504` vs Frozen Hybrid=`0.7887`.
- Hybrid FP/doc=`5.769`, missed SYMPTOM/doc=`0.238`.
