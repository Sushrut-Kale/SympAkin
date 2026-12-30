# Resource Scheduling Report

Lazy loading for Indic ASR, Marathi TTS, and isolated `.venv_mt` IndicTrans2 worker avoids simultaneous VRAM saturation on 8 GB RTX 5050. Bounded semaphores enforce backpressure (`HTTP 429`).
