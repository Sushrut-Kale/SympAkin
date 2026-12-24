# Training Monitoring Report

- Append-only JSONL & CSV loggers (`LocalTrainingLogger`) tracked loss, validation F1, ECE, epoch runtime, and peak CUDA VRAM with strict NaN/Inf early abort checks.
- GPU Smoke Test loss: `1.8746` (`18.68 MiB`).
- Highest training VRAM across all V4.0-C runs: `2755.3 MiB` on `NVIDIA GeForce RTX 5050 Laptop GPU` (well within `8150.56 MiB` limit; zero OOM events).
