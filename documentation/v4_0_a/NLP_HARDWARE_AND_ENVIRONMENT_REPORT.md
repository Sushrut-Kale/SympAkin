# SYMPAKIN V4.0-A HARDWARE, OS, WDAC & ENVIRONMENT REPORT

Inspected Timestamp: `2026-12-24`

## 1. Host Hardware & Operating System Profile

| Component | Measured Specification |
| --- | --- |
| Operating System | `Windows-11-10.0.26300-SP0` (`AMD64`) |
| CPU | `Intel64 Family 6 Model 183 Stepping 1` (`20` physical / `28` logical cores) |
| System RAM | `15.71 GiB` total (`5.17 GiB` available under active desktop load) |
| GPU | `NVIDIA GeForce RTX 5050 Laptop GPU` — `8,151 MiB` total VRAM (`7,910 MiB` free), Driver `610.74` |
| Storage (`S:/`) | `240.37 GiB` free / `488.28 GiB` total |
| Python Runtime | `3.13.13` (`MSC v.1944 64 bit AMD64`) in `S:\SympAkin\.venv` |
| OS Security Policy | Windows Defender Application Control (WDAC) active — blocks freshly compiled/unsigned `.pyd` binaries (previously observed on `sklearn.svm._libsvm`, `hypothesis._native`). OS protections preserved intact. |

## 2. NLP & Data Library Compatibility Matrix

| Library | Installed in `.venv` | Verified Version | Status & Notes |
| --- | --- | --- | --- |
| `pyarrow` | YES | `26.0.1` | WDAC-verified; streaming Parquet read/write |
| `duckdb` | YES | `2.0.1` | WDAC-verified; out-of-core predicate pushdown SQL over >64 GiB repo |
| `pandas` | YES | `3.1.2` | WDAC-verified |
| `numpy` | YES | `2.5.5` | WDAC-verified |
| `scipy` | YES | `1.18.1` | WDAC-verified; sparse TF-IDF & statistical tests |
| `rapidfuzz` | YES | `4.0.0` | WDAC-verified; fast C++ edit/token distance |
| `lightgbm` | YES | `4.7.0` | WDAC-verified |
| `polars` | NO | — | Not required; `duckdb` + `pyarrow` handle streaming cleanly |
| `spacy` / `scispacy` / `medspacy` | NO | — | Not installed; Python 3.13 + `scispacy`/`nmslib` compilation & WDAC pose binary hazards |
| `torch` / `transformers` / `tokenizers` / `sentence_transformers` | NO | — | Deferred to V4.0-C neural phase; must verify signed PyTorch CUDA 12.8+ wheels (RTX 5050 `sm_120`) under WDAC without disabling OS security |

## 3. Feasible V4.0 Training & Processing Configuration

- **V4.0-A & V4.0-B Architecture (Zero Risk):** Strictly use streaming `duckdb`, `pyarrow`, `rapidfuzz`, `numpy`, `scipy`, and deterministic regex/trie/context rules inside the `5.17 GiB` RAM envelope (`batch_size <= 25,000` rows, zero bulk loading of the 64.45 GiB repo).
- **Future V4.0-C GPU Feasibility (`8,151 MiB` VRAM):** Supports compact encoders (`DistilBERT`, `MiniLM`, `DeBERTa-v3-small`, `BiomedBERT-base`, `110M` max with `fp16` + `batch_size=8..16` + `grad_accum=2..4`), conditional on signed WDAC-compatible Python 3.13 + CUDA 12.8+ PyTorch wheels or a lighter ONNX/LightGBM + TF-IDF fallback if WDAC restricts custom Torch CUDA DLLs.
