# SympAkin Local Companion & Offline Runtime

Run SympAkin completely on `127.0.0.1` (loopback only — never `0.0.0.0`).

## First-Run Check
```powershell
.\deployment\local\first-run-check.bat
```
or directly:
```powershell
.\.venv\Scripts\python.exe -m companion.launcher check
```

## Launch Offline (Strongest Privacy Boundary)
```powershell
.\Start-SympAkin.bat
```
Open the printed loopback URL (default `http://127.0.0.1:8000/`). No internet, Vercel, or Render connection is used.

## Pair with Hosted Website (Explicit Opt-In)
```powershell
set SYMPAKIN_ALLOWED_PAIRING_ORIGINS=https://<your-vercel-app>.vercel.app
.\.venv\Scripts\python.exe -m companion.launcher start --open-hosted https://<your-vercel-app>.vercel.app
```
Click **Connect Local Engine** → **Request Pairing Code**, then enter the 8-character code printed in the local console. Pairing tokens are held in memory only and revoked immediately on **Disconnect**.
