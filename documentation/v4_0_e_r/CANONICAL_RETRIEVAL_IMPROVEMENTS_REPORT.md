# Canonical Concept Retrieval & Ranking (`validation`, `n=500` Positives)
- Added stem-normalized surface/canonical channels + expanded safe clinical abbreviations in `multichannel_retriever.py` + token-Jaccard & ontology weights in `candidate_ranker.py`.
- Baseline -> Remediated: Top-1 `0.332 -> 0.342`, Top-3 `0.474 -> 0.48`, MRR@5 `0.407 -> 0.4126`, Recall@50 `0.772`.
