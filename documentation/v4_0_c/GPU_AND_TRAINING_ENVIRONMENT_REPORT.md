# GPU & Training Environment Report

- OS: `Windows-10-10.0.26300-SP0` with active WDAC policy intact (`S:/.venv` untouched; dedicated GPU env at `S:/.venv_nlp` on Python `3.11.9`).
- GPU: `NVIDIA GeForce RTX 5050 Laptop GPU`, Compute Capability `12.0`, `8150.56 MiB` VRAM, PyTorch `2.11.0+cu128` (CUDA `12.8`), FP16 & BF16 supported.
- WDAC findings: `_regex.pyd` and `pyarrow._parquet.pyd` were blocked by WDAC inside `.venv_nlp`. Respected WDAC without bypassing security controls by using stdlib `re` fallback for WordPiece tokenizers (`wdac_compat.py`) and JSONL training caches exported via `.venv`. Offline `transformers` hub-kernel loading (`kernels-community/activation`) explicitly disabled.
