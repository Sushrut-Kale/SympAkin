# Hardware Environment Report (V8.0)

- OS: Windows 11 Home `10.0.26300`
- RAM: `15.71 GB`, Logical CPUs: `28`
- Free disk: `S: 209.43 GB`, `C: 135.56 GB`
- Discrete GPU: **`NVIDIA GeForce RTX 5050 Laptop GPU` (`8151 MiB` VRAM, driver `610.74`)** — directly visible via `nvidia-smi` AND CUDA active in `.venv_nlp` (`torch 2.11.0+cu128`) & `.venv_voice` (`torch 2.11.0+cu128`).
- Python envs: `.venv` (3.13.13), `.venv_nlp` (3.11.9, transformers 5.27.1), `.venv_voice` (3.11.9, CUDA PyTorch + ONNX), **`.venv_mt` (transformers 4.47.1, CPU isolated)**.
