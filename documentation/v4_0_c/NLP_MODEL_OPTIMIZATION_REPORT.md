# Model Optimization & Quantization Report

- Dynamic INT8 Linear Quantization (`torch.qint8` on CPU) vs FP32 CPU & FP16 CUDA benchmarked on `60` validation NER documents:
  - CPU FP32: `val_sub60_micro_f1 = 0.4919`, Mean Latency `121.11 ms`, P95 `142.47 ms`.
  - CPU INT8 Dynamic: `val_sub60_micro_f1 = 0.3724` (F1 delta `-0.1195`), Mean Latency `85.44 ms`, P95 `134.97 ms`.
  - GPU FP16: `val_sub60_micro_f1 = 0.4919`, Mean Latency `72.11 ms`, P95 `93.61 ms`.
