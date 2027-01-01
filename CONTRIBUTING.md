# Contributing to SympAkin

1. Keep medical AI inference local-only (do **not** introduce OpenAI, Gemini, Claude, or other hosted AI inference APIs).
2. Preserve confirmation-first HMAC-signed evidence handling, emergency safety screening, and Hindi/Marathi ASR restrictions unless independently qualified.
3. Run verification before opening a pull request:
   - Frontend: `cd frontend && npm run typecheck && npm run lint && npm test && npm run build`
   - Cloud Lite & Hybrid tests: `pytest backend/tests/test_v9_2_hybrid_and_pairing.py -v`
4. Never commit `.env` files, API keys, SQLite/DuckDB databases, audio recordings, raw medical datasets, or model weights exceeding GitHub's 100 MB repository limit.
