# Cross-Environment Regression Test Report
- `.venv` (`backend/tests`, `ml/tests`, `medical_data_repository/10_tests`, `nlp/tests` rules): **134 passed, 0 failed** (`272.272s`) — backend `48`, ml `28`, dataset `20`, nlp `38`.
- `.venv_nlp` (`test_v4_0_c_models.py`): **7 passed, 0 failed** (`14.901s`).
- `.venv_voice` (`voice/tests`): **7 passed, 0 failed** (`107.068s`).
- `frontend` (`eslint`, `tsc -b && vite build`, `vitest`): **27/27 passed, 0 lint/TS errors**.
- `Playwright E2E`: **32/32 voice scenarios PASS** (`0` CSP console errors).
