# Association Reasoning Evaluation (Cohorts 1 & 4 + Patient-Level DDXPlus Retrieval)

## Finding 1: Patient-Level DDXPlus Retrieval Against Pre-Bridge V5.0-B CohortBundle (N=200)
When feeding unbridged DDXPlus evidence IDs directly into V5.0-B Cohort 4 (`cohort_4_research_only` 13,079 diseases; `cohort_4_unrestricted` 4,535 diseases):
- **Cohort 4 Research-Only:** `n=200`, `recall@10=0.0`, `abstention_rate=1.0` (`Wilson 95% CI [0.0, 0.01885]`), `random_expected_recall@10=0.000765`.
- **Root Cause:** Direct `CohortBundle.ddx_eid_to_symptom_id` only contained 4 pre-bridge DDXPlus symptom mappings; without applying the V5.0-C 223-evidence crosswalk first (`evidence_projection.py`), DDXPlus symptom queries abstain on CohortBundle.

## Finding 2: V5.0-B Graph & Held-Out Source Association Evaluation (`n=100` Cohort 4)
- **Leakage-Free Held-Out Source Benchmark (`n=80`):** `recall_retrieved=1.0`, `top1=0.65`, `top5=0.8125`, `top10=0.85`, `mrr=0.726` `[0.653, 0.7979]`.

| Baseline (Cohort 4 Held-Out n=100) | Top-1 | Top-3 | Top-5 | Top-10 | MRR | NDCG@10 | Abstention |
|---|---|---|---|---|---|---|---|
| random | 0.0100 | 0.0100 | 0.0200 | 0.0300 | 0.0239 | 0.0172 | 0.0000 |
| dataset_frequency | 0.5700 | 0.9200 | 0.9500 | 0.9800 | 0.7379 | 0.7981 | 0.5800 |
| raw_overlap | 0.9900 | 1.0000 | 1.0000 | 1.0000 | 0.9933 | 0.9950 | 0.0000 |
| jaccard | 0.4700 | 0.6100 | 0.6800 | 0.7300 | 0.5640 | 0.5983 | 0.0900 |
| cosine | 0.7000 | 0.8200 | 0.8800 | 0.9100 | 0.7721 | 0.8025 | 0.0000 |
| idf_weighted | 0.9900 | 1.0000 | 1.0000 | 1.0000 | 0.9933 | 0.9950 | 0.0000 |
| bm25 | 0.7700 | 0.9000 | 0.9000 | 0.9300 | 0.8363 | 0.8577 | 0.0000 |
| frequency_aware | 0.6100 | 0.8000 | 0.8400 | 0.9100 | 0.7230 | 0.7646 | 0.0000 |
| source_aware | 0.8200 | 0.9500 | 0.9700 | 0.9900 | 0.8883 | 0.9134 | 0.0000 |
| combined_conflict_aware | 0.6400 | 0.8300 | 0.8500 | 0.9100 | 0.7412 | 0.7788 | 0.0000 |
