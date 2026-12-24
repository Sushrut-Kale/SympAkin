# NLP-TO-BACKEND EVIDENCE MAPPING REPORT

Modules: [evidence_mapper.py](../../nlp/integration/evidence_mapper.py) & [evidence_validator.py](../../nlp/integration/evidence_validator.py)

- Supports the **223** official DDXPlus evidence schemas (`49` benchmark pathologies), plus severity-modifier prefix stripping (`"severe headache" -> headache -> E_53`) and localized chest pain mapping (`"chest pain" -> E_55@V_101` + companion `E_53=PRESENT`).
- Explicitly preserves `UNSUPPORTED` concepts (`"Vertigo"`, `"Body temperature measurement"`, medications) and `NOT_APPLICABLE` statements (`DISEASE`, `FAMILY_MEMBER`, `HYPOTHETICAL`, `HISTORICAL PRESENT`) outside DDXPlus probabilistic inference without forcing fake `E_*` codes or `ABSENT` defaults.
