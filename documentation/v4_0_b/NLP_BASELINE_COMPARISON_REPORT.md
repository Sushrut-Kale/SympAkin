# BASELINE ALGORITHM COMPARISON REPORT (A–F)

| Task / Dataset (Permitted Dev/Synth Only) | Method | Exact F1 | Relaxed F1 | Key Auxiliary Metric |
| --- | --- | --- | --- | --- |
| MedMentions `val` (`n=250`, SYMPTOM+DISEASE) | Baseline A (V4.0-A LF) | `0.0318` | `0.0368` | `FP=3008` |
| MedMentions `val` (`n=250`, 5 labels) | Baseline B (Aho-Corasick Trie) | `0.0974` | `0.1643` | `ANATOMY F1=0.2507` |
| MedMentions `val` (`n=250`, 5 labels) | Baseline F (Full Hybrid V4.0-B) | `0.1103` | `0.1373` | `FP reduced 4283 -> 3718` |
| NCBI Disease `val` (`n=100`, DISEASE) | Baseline B / Baseline F | `0.2822` / `0.281` | `0.6448` / `0.4555` | Precision `0.3981` -> `0.5066` |
| Semantic `val` (`400 pos / 182 hard_neg`) | Baseline D (BM25 / RapidFuzz / Combined) | `0.0699` / `0.3398` / `0.2189` | — | Unrelated FP `0.0` across all; hard-neg FP `0.4396` |
| Controlled Context & Answers | Baseline E/F (Context + Answer Parser) | `1.0` Neg F1 / `1.0` Ans Acc | — | `12/12` Exp & Temp, `9/9` Spell |
