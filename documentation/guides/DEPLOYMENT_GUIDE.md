# Deployment Guide (Vercel + Render + GitHub Releases)

> **Execution boundary:** No public push, Vercel deploy, Render deploy, or Release upload is performed without explicit authorization.

## 1. Generate Clean Allowlisted Exports
```powershell
.\.venv\Scripts\python.exe scripts\export_deployment.py --output releases\9.2.0\exports
```
The exporter blocks `.env`, private keys, SQLite/DuckDB files, `.parquet`, `.safetensors`, `.onnx`, `.wav`, and regex-matched API keys.

## 2. Deploy Cloud Lite Backend to Render (Free Tier)
- Official verified limits: **512 MB RAM**, **0.1 CPU**, spins down after **15 min** inactivity (~1 min cold start), **5 GB/mo** outbound bandwidth, **750 instance hrs/mo**.
- Push `releases/9.2.0/exports/render-cloud-lite/` to a clean repo (or use `deployment/render/render.yaml` / `Dockerfile`).
- Build command: `pip install --no-cache-dir -r deployment/render/requirements-cloud-lite.txt`
- Start command: `uvicorn backend.cloud_lite.app:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log`
- Health check path: `/health/ready`
- Set `SYMPAKIN_CLOUD_ALLOWED_ORIGINS` to your exact Vercel URL (never `*`).

## 3. Deploy Frontend to Vercel (Hobby Plan)
- Official verified limits: **strictly personal / non-commercial**, **100 GB/mo** Fast Data Transfer, **1M CDN requests/mo**, **100 deployments/day**.
- Import `releases/9.2.0/exports/vercel-frontend/`, preset `Vite`, build `npm run build`, output `dist`.
- Set public `VITE_*` variables from `deployment/vercel/.env.production.example` (zero secrets).

## 4. Publish Eligible Release Assets on GitHub Releases
- Official verified limits: **`< 2 GiB` per asset**, up to `1,000` assets/release, unlimited bandwidth.
- Upload `SympAkin-9.2.0-Windows-Core.zip`, `SympAkin-9.2.0-Developer.zip`, `Whisper-large-v3-turbo-local-ASR.zip` (`1.51 GiB`, MIT), `RELEASE_MANIFEST.json`, and `SHA256SUMS.txt`.
- Do **not** upload `medical_data_repository/`, restricted datasets, or unresolved GPL bundles without review.

## 5. Browser Local-Network Compatibility Note
Hosted HTTPS → `http://127.0.0.1:8000` behavior depends on browser local-network access prompts and mixed-content policies (Chrome/Edge prompt; strict modes or some browsers block loopback from HTTPS). Use the **local offline frontend** (`http://127.0.0.1:8000/`) as the guaranteed fallback.
