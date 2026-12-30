# V7.0-A Preflight Report

- Verified `FINAL_VOICE_STATUS_V7_0_A.json` present on disk (ASR CUDA prompted medical WER `0.0202`).
- Backed up V7.0-A doctor GLBs to `artifacts/digital_human_v7_0_b/models/baseline_v7_0_a/` prior to rig rebuild.
- Verified CSP `media-src 'self' blob:;` fix in `frontend/index.html` and re-tested across full `647.7s` sustained final-build workload (`0` CSP errors).
- Audited WDAC constraints (`WinError 4551` blocks unsigned `ffmpeg.exe`/`ctranslate2`; all muxing uses signed PyAV `av==18.1.1`).
