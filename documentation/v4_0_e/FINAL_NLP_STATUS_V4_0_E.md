# SYMPAKIN V4.0-E Final Independent Evaluation Report
**Final Classification:** **`NLP EVALUATED — CRITICAL REMEDIATION REQUIRED`**
**Acceptance Gates:** `36` PASS / `1` FAIL / `1` BLOCKED (out of `38`)

- **Frozen Release Integrity:** Verified V2 `67/67`, V4.0-A `117/117`, `4/4` Safetensors models, `2/2` vector indexes, and `20` code files zero post-freeze drift.
- **Independent NER (`745` gold docs):** BiomedBERT Micro F1 `0.5981` (`SYMPTOM 0.5302`) vs Frozen Hybrid `0.5659` (`SYMPTOM 0.2821`) vs Unrestricted Rules `0.1165`.
- **Independent Semantic & Retrieval (`8,658` pairs / `3,647` queries / `1,277` hard-negs):** BGE Pair F1 `0.8595`, Canonical Top-1 `0.459`, Top-3 `0.618`, Top-5 `0.674`, Recall@50 `0.9166`, Hard-Neg FPR `0.0963`, Ambiguous Handled `50.6%`.
- **Context & Dialogue (`LOCAL_WEAK_SUPERVISION_1.0.0`):** Assertion rules macro-F1 `0.698` (comma-clause failure localized in `5/40` dev sims -> Policy B commit precision `0.9474`); Dialogue Answer DistilBERT accuracy `0.9901`.
- **Infrastructure & Security:** Combined RSS `776.76 MB`, `0` outbound network attempts, all `78` automated tests passing.
- **Qualification Decision:** Automatic commit qualification **FAILED**; proceed exclusively to **V4.0-E-R remediation** + Confirmation-First enforcement + fresh independent patient-language test collection before V4.1.
