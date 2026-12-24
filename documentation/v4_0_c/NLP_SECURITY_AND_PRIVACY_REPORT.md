# NLP Security & Privacy Audit Report

- Zero `.pkl`/`.pickle` model weights anywhere in `artifacts/nlp_v4_0_c/`; registry actively blocks unsafe pickle formats and enforces SHA256 verification before load.
- `trust_remote_code=False` enforced globally; `USE_HUB_KERNELS=NO`, `HF_HUB_DISABLE_TELEMETRY=1`, `WANDB_DISABLED=true`.
- Zero external API calls (`OpenAI`, `Gemini`, `Claude`, external embeddings) and zero telemetry transmission.
- License tiers strictly partitioned across retrieval indexes (`retrieval_index_unrestricted` vs `retrieval_index_research`).
