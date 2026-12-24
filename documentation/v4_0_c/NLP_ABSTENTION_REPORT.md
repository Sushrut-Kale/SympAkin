# NLP Abstention & Clarification Policy Report

- **Token/Span Abstention**: `LocalMedicalNLPEngine` suppresses entity spans whose calibrated softmax probability falls below `0.45`.
- **Semantic Similarity & Margin Abstention**: Retrieval index abstains when `top1_cosine < 0.56` and raises `needs_clarification=True` when `top1 - top2_distinct_concept < 0.03`.
- Measured validation behavior: `0.002` abstention rate on valid validation positive concepts, while `62/100` ambiguous pairs triggered abstention or clarification cleanly.
