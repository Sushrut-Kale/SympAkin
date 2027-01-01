# Render Cloud Lite Deployment (SympAkin 9.2.0)

## Official Free-Tier Limits (Verified)
- **RAM**: 512 MB
- **CPU**: 0.1 vCPU
- **Idle Spin-Down**: After 15 minutes of inactivity (~1 min cold start)
- **Outbound Bandwidth**: 5 GB / month (Hobby workspace)
- **Instance Hours**: 750 hours / month

## Settings in Render Dashboard
1. Import the clean exported Cloud Lite directory (generated via `scripts/export_deployment.py`).
2. Render automatically detects `render.yaml`, or configure manually:
   - **Runtime**: Python `3.13.3` (or Docker using `Dockerfile`)
   - **Build Command**: `pip install --no-cache-dir -r deployment/render/requirements-cloud-lite.txt`
   - **Start Command**: `uvicorn backend.cloud_lite.app:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log`
   - **Health Check Path**: `/health/ready`
3. Set `SYMPAKIN_CLOUD_ALLOWED_ORIGINS` to your exact Vercel origin (e.g. `https://sympakin.vercel.app`) — **never `*`**.
4. `SYMPAKIN_CLOUD_SIGNING_KEY` is generated automatically by Render (`generateValue: true`).

## Memory Design
Only 5 lightweight packages are installed (`fastapi`, `uvicorn`, `pydantic`, `numpy`, `starlette`). Zero PyTorch, CUDA, DuckDB, ONNX Runtime, SciPy, Pandas, PyMuPDF, Whisper, or TTS dependencies are present.
