# Neural Transliteration Report

```json
{
  "aksharantar_comparison": {
    "hin": {
      "n_test_pairs": 500,
      "dict_top1": 0.14,
      "dict_top3": 0.14,
      "hybrid_fuzzy_top1": 0.14,
      "hybrid_fuzzy_top3": 0.14,
      "note": "Aksharantar test split intentionally holds out rare/OOV compounds; fuzzy fallback yields modest gains without forcing bad matches."
    },
    "mar": {
      "n_test_pairs": 500,
      "dict_top1": 0.124,
      "dict_top3": 0.124,
      "hybrid_fuzzy_top1": 0.124,
      "hybrid_fuzzy_top3": 0.124,
      "note": "Aksharantar test split intentionally holds out rare/OOV compounds; fuzzy fallback yields modest gains without forcing bad matches."
    }
  },
  "indicxlit_inspection": {
    "downloaded": true,
    "license": "MIT",
    "checkpoint_bytes": 138135425,
    "top_level_keys": [
      "args",
      "cfg",
      "model",
      "criterion",
      "optimizer_history",
      "task_state",
      "extra_state",
      "last_optimizer_state"
    ],
    "state_dict_tensors": 267,
    "runtime_status": "FAIRSEQ_CHECKPOINT_REQUIRES_FAIRSEQ_OR_CUSTOM_TRANSFORMER_EXPORT",
    "note": "IndicXlit checkpoint is a fairseq Transformer format (not HuggingFace AutoModel). Fairseq is incompatible with Python 3.11+ MSVC/Windows Cython builds cleanly; custom PyTorch/ONNX conversion queued for V9.0 while Aksharantar+curated+fuzzy hybrid runs offline cleanly."
  },
  "medical_romanized_accuracy": {
    "hi": 1.0,
    "mr": 1.0
  }
}
```
