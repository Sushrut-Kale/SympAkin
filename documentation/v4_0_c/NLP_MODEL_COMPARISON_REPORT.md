# V4.0-C Model Comparison Summary

1. **Medical NER**: `biomedbert_gold_plus_weak_s42` (`0.6136` micro F1) > `biomedbert_gold_s42` (`0.6120`) > `distilbert_gold_s42` (`0.5174`) > `distilbert_gold_weighted_s42` (`0.4340`).
2. **Semantic Matching**: Fine-tuned `bge-small-en-v1.5` (`PR-AUC=0.9935`, `F1=0.9514`, `HardNeg FP=0.2857`) > Fine-tuned `all-MiniLM-L6-v2` (`0.9898`, `0.9449`, `0.3143`) > Zero-shot baselines (`HardNeg FP=0.9714`).
3. **Assertion (Weak-Label Agreement)**: `Multi-Task DistilBERT` (`mf1=0.7287`, `acc=0.9669`) > independent calibrated `distilbert_assertion` (`mf1=0.7242`, `acc=0.9587`) > `TF-IDF LogisticRegression` (`mf1=0.5438`) — while `V4.0-B Deterministic Rules` retain higher weak-label `macro_f1=0.9327` (`acc=0.9174`).
4. **Dialogue Answer**: `distilbert_answer` (`acc=0.996`, `macro_f1=0.995`) > TF-IDF (`acc=0.9277`, `macro_f1=0.8503`) > V4.0-B Rules (`acc=0.2972`).
