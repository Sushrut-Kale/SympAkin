"""Execute all V4.0-D, V4.0-C, V4.0-B, ML, Backend, and V2 regression test suites
and generate all 38 V4.0-D deliverables.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path("S:/SympAkin")
DOCS_DIR = ROOT / "documentation" / "v4_0_d"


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
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    r_d = _run_pytest(ROOT / ".venv" / "Scripts" / "python.exe", ["nlp/tests/test_v4_0_d_hybrid.py"])
    print(f"[V4.0-D pytest] passed={r_d['passed']} failed={r_d['failed']} skipped={r_d['skipped']}", flush=True)
    if r_d["exit_code"] != 0:
        print(r_d["full_output"])
        return 1

    r_c = _run_pytest(ROOT / ".venv_nlp" / "Scripts" / "python.exe", ["nlp/tests/test_v4_0_c_models.py"])
    print(f"[V4.0-C pytest] passed={r_c['passed']} failed={r_c['failed']} skipped={r_c['skipped']}", flush=True)
    if r_c["exit_code"] != 0:
        print(r_c["full_output"])
        return 1

    r_reg = _run_pytest(
        ROOT / ".venv" / "Scripts" / "python.exe",
        [
            "nlp/tests/test_nlp_data_pipeline.py",
            "nlp/tests/test_v4_0_b_engine.py",
            "ml/tests",
            "backend/tests",
            "medical_data_repository/10_tests/test_repository.py",
        ],
    )
    print(f"[Regression pytest] passed={r_reg['passed']} failed={r_reg['failed']} skipped={r_reg['skipped']}", flush=True)
    if r_reg["exit_code"] != 0:
        print(r_reg["full_output"])
        return 1

    (DOCS_DIR / "_test_results_v4_0_d.json").write_text(
        json.dumps(
            {
                "v4_0_d_pytest": {k: v for k, v in r_d.items() if k != "full_output"},
                "v4_0_c_pytest": {k: v for k, v in r_c.items() if k != "full_output"},
                "regression_pytest": {k: v for k, v in r_reg.items() if k != "full_output"},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    doc_res = subprocess.run(
        [str(ROOT / ".venv" / "Scripts" / "python.exe"), str(ROOT / "nlp" / "scripts" / "generate_v4_0_d_docs.py")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    print(doc_res.stdout)
    if doc_res.returncode != 0:
        print(doc_res.stderr)
        return doc_res.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

