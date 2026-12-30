# Hardware & Environment Report

- OS: Windows 11 Home (10.0.26300)
- RAM: 15.71 GB
- Logical CPUs: 28
- Storage Free: S: 215.19 GB, C: 135.70 GB
- GPU State Observed: During initial battery (`54%`) inspection, discrete `NVIDIA GeForce RTX 5050 Laptop GPU` reported PnP Status=`Unknown` (`torch.cuda.is_available() == False`). During final AC-powered benchmark (`task-8443`) and speech eval, RTX 5050 was active: WebGL renderer `ANGLE (NVIDIA, Vulkan 1.4.341 (NVIDIA NVIDIA GeForce RTX 5050 Laptop GPU (0x00002DD8)), NVIDIA)`, speech eval `device_mode=cuda`. Dedicated GPU VRAM usage was not directly readable because `nvidia-smi` returned insufficient permissions.
- Python venvs: `.venv` (3.13.13), `.venv_nlp` (3.11.9, sentencepiece+sacremoses+indic-nlp-library+einops), `.venv_voice` (3.11.9, torch 2.11+cu128, PyAV, Kokoro, Piper, espeakng_loader).
