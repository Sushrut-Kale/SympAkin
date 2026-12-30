# Semantic Retrieval Report

```json
{
  "minilm_l12_v2_baseline": {
    "model": "paraphrase-multilingual-MiniLM-L12-v2",
    "device": "cuda",
    "elapsed_sec": 8.08,
    "by_lang": {
      "hi": {
        "n": 15,
        "top1": 0.7333,
        "top3": 0.9333
      },
      "mr": {
        "n": 15,
        "top1": 0.4667,
        "top3": 0.6
      }
    },
    "hard_negative_polarity_cosine": 0.7091,
    "polarity_gate_required": true
  },
  "multilingual_e5_small": {
    "model": "intfloat/multilingual-e5-small",
    "device": "cuda",
    "elapsed_sec": 3.19,
    "by_lang": {
      "hi": {
        "n": 15,
        "top1": 0.6667,
        "top3": 0.8
      },
      "mr": {
        "n": 15,
        "top1": 0.2,
        "top3": 0.3333
      }
    },
    "hard_negative_polarity_cosine": 0.927,
    "polarity_gate_required": true
  },
  "l3cube_marathi_sbert_nli": {
    "model": "l3cube-pune/marathi-sentence-bert-nli",
    "device": "cuda",
    "elapsed_sec": 1.89,
    "by_lang": {
      "hi": {
        "n": 15,
        "top1": 0.7333,
        "top3": 0.9333
      },
      "mr": {
        "n": 15,
        "top1": 0.6667,
        "top3": 0.8
      }
    },
    "hard_negative_polarity_cosine": 0.6442,
    "polarity_gate_required": true
  }
}
```
Hybrid lexicon + explicit-polarity gate:
```json
{
  "by_lang": {
    "hi": {
      "n": 15,
      "hit_rate": 0.9333
    },
    "mr": {
      "n": 15,
      "hit_rate": 1.0
    }
  },
  "polarity_disambiguation_ok": true
}
```
