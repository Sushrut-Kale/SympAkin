"""Execute all V4.0-E, V4.0-D, V4.0-C, and 57 core regression test suites and generate all 41 deliverables."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path("S:/SympAkin")
DOC_E = ROOT / "documentation" / "v4_0_e"


def _run_pytest(py: Path, targets: list[str]) -> dict:
    res = subprocess.run([str(py), "-m", "pytest", *targets, "-v", "--tb=short"], cwd=str(ROOT), capture_output=True, text=True)
    out = res.stdout + "\n" + res.stderr
    mp = re.search(r"(\d+)\s+passed", out)
    mf = re.search(r"(\d+)\s+failed", out)
    ms = re.search(r"(\d+)\s+skipped", out)
    me = re.search(r"(\d+)\s+error", out)
    return {
        "exit_code": res.returncode,
        "passed": int(mp.group(1)) if mp else 0,
        "failed": (int(mf.group(1)) if mf else 0) + (int(me.group(1)) if me else 0),
        "skipped": int(ms.group(1)) if ms else 0,
        "full_output": out,
    }


def main() -> int:
    DOC_E.mkdir(parents=True, exist_ok=True)
    suites = [
        ("v4_0_e_pytest", ROOT / ".venv" / "Scripts" / "python.exe", ["nlp/tests/test_v4_0_e_evaluation_and_safety.py"]),
        ("v4_0_d_pytest", ROOT / ".venv" / "Scripts" / "python.exe", ["nlp/tests/test_v4_0_d_hybrid.py"]),
        ("v4_0_c_pytest", ROOT / ".venv_nlp" / "Scripts" / "python.exe", ["nlp/tests/test_v4_0_c_models.py"]),
        ("regression_pytest", ROOT / ".venv" / "Scripts" / "python.exe", [
            "nlp/tests/test_nlp_data_pipeline.py",
            "nlp/tests/test_v4_0_b_engine.py",
            "ml/tests",
            "backend/tests",
            "medical_data_repository/10_tests/test_repository.py",
        ]),
    ]
    res_map = {}
    for name, py, targets in suites:
        r = _run_pytest(py, targets)
        print(f"[{name}] passed={r['passed']} failed={r['failed']} skipped={r['skipped']}", flush=True)
        res_map[name] = {k: v for k, v in r.items() if k != "full_output"}
        if r["exit_code"] != 0:
            print(r["full_output"])
            return 1

    (DOC_E / "_test_results_v4_0_e.json").write_text(json.dumps(res_map, indent=2), encoding="utf-8")
    doc_p = subprocess.run(
        [str(ROOT / ".venv" / "Scripts" / "python.exe"), str(ROOT / "nlp" / "scripts" / "generate_v4_0_e_docs.py")],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    print(doc_p.stdout)
    if doc_p.returncode != 0:
        print(doc_p.stderr)
        return doc_p.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
