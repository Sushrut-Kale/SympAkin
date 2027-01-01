# Troubleshooting Guide

| Symptom | Cause | Verified Fix |
| --- | --- | --- |
| Render demo takes ~1 min to respond | Free tier spins down after 15 min idle | Wait for bounded wake-up backoff on `/connect`, retry, or run locally. |
| "Local engine not detected" | Companion not started, wrong port, or browser blocked loopback | Launch `Start-SympAkin.bat`, verify port matches, or open `http://127.0.0.1:8000/` directly. |
| Pairing returns `403 ORIGIN_NOT_ALLOWED` | Hosted URL not allowlisted | Set exact `SYMPAKIN_ALLOWED_PAIRING_ORIGINS=https://your-site.vercel.app` (no wildcard). |
| Pairing returns `409 VERSION_MISMATCH` | Major versions differ | Update Core ZIP or use matching website release. |
| Port `8000` already in use | Existing process on port | Close old process or pass `--auto-port`. |
| `Start-SympAkin.bat` fails in Unicode folder | Windows `cmd.exe` non-ACP path quirk | Run `.\.venv\Scripts\python.exe scripts\launch_sympakin.py --auto-port`. |
| Voice / TTS disabled | Core edition excludes neural workers, or pack missing | Install `.venv_voice` + eligible voice/ASR packs; check `/connect` capability table. |
| Hindi / Marathi ASR returns `422` | Exceeds 20% WER threshold; disabled by default | Use typed Hindi/Marathi input. |
| WebGL unavailable / slow rendering | Software GL or constrained device | Switch to `2D_FALLBACK` in `/settings`. |
