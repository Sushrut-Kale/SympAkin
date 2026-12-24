# NLP DATA PIPELINE REPRODUCIBILITY GUIDE

All stages execute deterministically (`seed=42`) offline from `S:/SympAkin/`:

```powershell
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\build_source_registry.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\extract_gold_ner.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\build_terminology.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\build_semantic_pairs.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\prepare_dialogues_and_questions.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\run_weak_supervision_and_context.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\export_and_freeze_v4_0_a.py
& "S:\SympAkin\.venv\Scripts\python.exe" -m pytest S:\SympAkin\nlp\tests S:\SympAkin\ml\tests S:\SympAkin\backend\tests -q
```
