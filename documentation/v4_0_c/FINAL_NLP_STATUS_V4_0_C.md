# SYMPAKIN V4.0-C Final NLP Status Report

**Classification:** `LOCAL NLP MODELS TRAINED WITH DOCUMENTED LIMITATIONS` (`30/30` Acceptance Gates PASS)

## Core Measured Outcomes
- **Medical NER (`biomedbert_gold_plus_weak_s42`)**: Validation `micro_f1 = 0.6136`, `relaxed_f1 = 0.7278`, `macro_f1 = 0.5093`, `SYMPTOM F1 = 0.5754`, `DISEASE F1 = 0.7684`.
- **Semantic Matching (`bge_small_en_v1_5_ft`)**: Validation `PR-AUC = 0.9935`, `F1 = 0.9514`, `hard_negative_fp_rate = 0.2857` (improved from `0.9714` zero-shot).
- **Local Semantic Retrieval**: `retrieval_index_unrestricted` (`11,730` entries, `7.935 MB`) and `retrieval_index_research` (`69,727` entries); Top-5 Recall `0.508`, MRR@5 `0.3919`, `1.05 ms/query`.
- **Context & Dialogue (Weak-Label Agreement)**: Assertion DistilBERT `acc=0.9587` (`mf1=0.7242`); Dialogue Answer DistilBERT `acc=0.996` (`mf1=0.995`).
- **Latency & Offline Verification**: CPU FP32 P95 `142.47 ms`, GPU FP16 P95 `93.61 ms`; `0` outbound network attempts on CPU & CUDA.
- **Automated Tests**: V4.0-C suite `7` passed / `0` failed; Full Regressions `57` passed / `0` failed.
