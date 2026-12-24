# FINAL TEST REPORT (V3.1)

Executed against repaired V3.1 codebase:

- **V3 / V3.1 Backend & ML Suite (`ml/tests` + `backend/tests`):** **`24 passed, 0 failed, 0 skipped`** (`2.86 s`)
- **V2 Dataset Repository Suite (`medical_data_repository/10_tests/test_repository.py`):** **`20 passed, 0 failed, 0 skipped`** (`32.05 s`)
- **Combined Total:** **`44 passed, 0 failed, 0 skipped`**
- **Measured Code Coverage (`backend.app` + `ml.model_registry` + `ml.preprocessing.leakage_prevention`):** **`91.12%`** (`1149` / `1261` statements)

| Module / Subpackage | Measured Coverage |
| --- | --- |
| `backend/app/api/v1/routes.py` | `100.0%` |
| `backend/app/config/settings.py` | `100.0%` |
| `backend/app/schemas/assessment.py` | `100.0%` |
| `backend/app/core/exceptions.py` | `97.67%` |
| `backend/app/explainability/explainer.py` | `97.37%` |
| `ml/model_registry/registry.py` | `95.92%` |
| `backend/app/main.py` | `95.0%` |
| `backend/app/safety/screener.py` | `93.83%` |
| `backend/app/knowledge_graph/retriever.py` | `89.8%` |
| `backend/app/security/auth_and_limits.py` | `89.66%` |
| `backend/app/questioning/eig_policy.py` | `88.75%` |
| `backend/app/terminology/resolver.py` | `88.46%` |
| `backend/app/services/assessment_service.py` | `87.3%` |
| `backend/app/sessions/repository.py` | `86.88%` |
| `ml/preprocessing/leakage_prevention.py` | `86.44%` |
| `backend/app/inference/math_engine.py` | `84.62%` |
