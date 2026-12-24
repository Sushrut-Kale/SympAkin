# V4.0-B REPRODUCIBILITY & EXECUTION COMMANDS

```powershell
& "S:\SympAkin\.venv\Scripts\python.exe" -m nlp.cli --text "I have a severe headache for two days but no fever."
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\run_v4_0_b_stage1_audit.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\run_v4_0_b_benchmarks_and_queue.py
& "S:\SympAkin\.venv\Scripts\python.exe" S:\SympAkin\nlp\scripts\generate_v4_0_b_docs.py
& "S:\SympAkin\.venv\Scripts\python.exe" -m pytest S:\SympAkin\nlp\tests S:\SympAkin\ml\tests S:\SympAkin\backend\tests -q
```
