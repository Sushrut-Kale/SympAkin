# SYMPAKIN V4.0-D Final Status Report
**Classification:** `HYBRID NLP OPERATIONAL WITH DOCUMENTED LIMITATIONS` (`31/31` Gates PASS)

- **Hybrid NER (890 val docs):** Micro F1 `0.5863`, `SYMPTOM F1 = 0.3319`.
- **Multi-Channel Retrieval (500 val pairs):** Candidate Recall@50 `0.772`, Top-1 `0.332`, Top-3 `0.474`, Top-5 `0.53`, MRR `0.407`, Hard-Neg FP `0.1714`, Ambiguous Handled `57.0%`.
- **E2E Dev Simulator (40 cases):** Hybrid evidence recall `0.7826`, incorrect commits `5`, Top-1 agreement vs manual `0.75`.
- **DuckDB Retrieval Speedup:** 10-thread P95 `820.86 ms -> 105.25 ms`.
- **Tests:** V4.0-D `7` + V4.0-C `7` + Core `57` passed (`0` failures).
