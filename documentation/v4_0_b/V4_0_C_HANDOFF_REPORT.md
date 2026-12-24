# V4.0-C HANDOFF REPORT (LOCAL TRANSFORMER & BI-ENCODER TRAINING)

- **Baseline Established:** V4.0-B (`p95 = 1.838 ms`, `944.19 RPS`, `57/57` passing tests) serves as the deterministic reproducible baseline for V4.0-C neural benchmarking.
- **Concrete Quantitative Targets Where V4.0-C Must Outperform V4.0-B:**
  1. Raise biomedical & patient NER exact F1 above V4.0-B's literature limits (`MedMentions val F1 = 0.1103`, `NCBI val F1 = 0.281`).
  2. Cut semantic hard-negative false-positive rate far below V4.0-B's `0.4396` using fine-tuned contrastive bi-encoders (`all-MiniLM-L6-v2` / `BiomedBERT`).
  3. Deduplicate `dialogue_turns.parquet` templates (`2,555` cross-split hashes) and prioritize human clinician adjudication of `750` review-queue items.
- **Host Constraints:** `RTX 5050 Laptop GPU` (`8,151 MiB` VRAM), Python `3.13.13`, active WDAC policy (verify signed PyTorch CUDA 12.8+ wheels cleanly before neural training).
