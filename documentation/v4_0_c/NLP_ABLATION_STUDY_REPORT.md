# Ablation Study Report

1. **General vs Domain-Pretrained Encoder (NER)**: `BiomedBERT-base` improved validation Micro F1 by `+0.0946` (`0.5174 -> 0.6120`) over `DistilBERT`.
2. **Class-Weighted Loss (NER)**: Inverse sqrt class weights degraded exact Micro F1 (`0.4340` vs `0.5174`), showing boundary precision requires unweighted loss.
3. **Gold-Only vs Gold+Filtered-Weak (NER)**: Adding `4,988` high-precision train-only weak turns at `weight=0.35` improved BiomedBERT Micro F1 (`0.6120 -> 0.6136`), Macro F1 (`0.5005 -> 0.5093`), and `SYMPTOM F1` (`0.5682 -> 0.5754`).
4. **Hard-Negative Oversampling (Semantic)**: Reduced BGE-small hard-negative false positive rate from `0.9714` to `0.2857`.
5. **Independent vs Multi-Task Context**: Joint 3-head Multi-Task DistilBERT outperformed independent single-task DistilBERT on Assertion (`0.7287` vs `0.7242`) and Experiencer (`0.9608` vs `0.7444`).
