"""Execute V4.0-C automated tests (.venv_nlp) and full regression suites (.venv),
save structured `_test_results_v4_0_c.json`, and run `generate_v4_0_c_docs.py`.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path("S:/SympAkin")
DOCS_DIR = ROOT / "documentation" / "v4_0_c"


def _run_pytest(python_exe: Path, targets: list[str]) -> dict:
    cmd = [str(python_exe), "-m", "pytest", *targets, "-v", "--tb=short"]
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    out = res.stdout + "\n" + res.stderr
    # Parse exact pytest summary numbers
    m_p = re.search(r"(\d+)\s+passed", out)
    m_f = re.search(r"(\d+)\s+failed", out)
    m_s = re.search(r"(\d+)\s+skipped", out)
    m_e = re.search(r"(\d+)\s+error", out)
    return {
        "exit_code": res.returncode,
        "passed": int(m_p.group(1)) if m_p else 0,
        "failed": (int(m_f.group(1)) if m_f else 0) + (int(m_e.group(1)) if m_e else 0),
        "skipped": int(m_s.group(1)) if m_s else 0,
        "summary_line": [ln for ln in out.splitlines() if "passed" in ln or "failed" in ln][-1:] or [out[-200:]],
        "full_output": out,
    }


def main() -> int:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    v40c_res = _run_pytest(
        ROOT / ".venv_nlp" / "Scripts" / "python.exe",
        ["nlp/tests/test_v4_0_c_models.py"],
    )
    print(f"[V4.0-C pytest] passed={v40c_res['passed']} failed={v40c_res['failed']} skipped={v40c_res['skipped']}", flush=True)
    if v40c_res["exit_code"] != 0:
        print(v40c_res["full_output"])

    reg_res = _run_pytest(
        ROOT / ".venv" / "Scripts" / "python.exe",
        [
            "nlp/tests/test_nlp_data_pipeline.py",
            "nlp/tests/test_v4_0_b_engine.py",
            "ml/tests",
            "backend/tests",
            "medical_data_repository/10_tests/test_repository.py",
        ],
    )
    print(f"[Regression pytest] passed={reg_res['passed']} failed={reg_res['failed']} skipped={reg_res['skipped']}", flush=True)
    if reg_res["exit_code"] != 0:
        print(reg_res["full_output"])

    payload = {
        "v4_0_c_pytest": {k: v for k, v in v40c_res.items() if k != "full_output"},
        "regression_pytest": {k: v for k, v in reg_res.items() if k != "full_output"},
    }
    (DOCS_DIR / "_test_results_v4_0_c.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if v40c_res["exit_code"] != 0 or reg_res["exit_code"] != 0:
        return 1

    # Generate all 41 documentation files cleanly using .venv
    doc_proc = subprocess.run(
        [str(ROOT / ".venv" / "Scripts" / "python.exe"), str(ROOT / "nlp" / "scripts" / "generate_v4_0_c_docs.py")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    print(doc_proc.stdout)
    if doc_proc.returncode != 0:
        print(doc_proc.stderr)
        return doc_proc.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
