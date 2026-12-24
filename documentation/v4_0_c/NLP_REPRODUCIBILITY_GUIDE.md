# NLP Reproducibility Guide

- Frozen dependency lock: `requirements_v4_0_c_train.lock.txt` (`S:/.venv_nlp`) and `S:/.venv` (data/backend).
- Reproducible command sequence:
  1. `S:/.venv/Scripts/python.exe nlp/scripts/run_v4_0_c_leakage_remediation.py`
  2. `S:/.venv/Scripts/python.exe nlp/scripts/prepare_v4_0_c_training_caches.py`
  3. `S:/.venv_nlp/Scripts/python.exe nlp/scripts/acquire_pretrained_models.py`
  4. `S:/.venv_nlp/Scripts/python.exe nlp/scripts/run_ner_experiments.py`
  5. `S:/.venv_nlp/Scripts/python.exe nlp/scripts/run_semantic_context_dialogue_training.py`
  6. `S:/.venv_nlp/Scripts/python.exe nlp/evaluation/run_v4_0_c_evaluation_and_benchmark.py`
  7. `S:/.venv_nlp/Scripts/python.exe -m pytest nlp/tests/test_v4_0_c_models.py`
