"""Independent physical file & archive verification audit across all 02_raw and 03_extracted datasets."""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REG_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"
OUT_JSON = REPO_ROOT / "06_quality_reports" / "schema_validation" / "physical_file_audit.json"

DATA_EXTS = {
    ".csv", ".tsv", ".parquet", ".json", ".jsonl", ".xlsx", ".xls", ".xpt",
    ".obo", ".owl", ".xml", ".hpoa", ".pkl", ".pickle", ".pk", ".sif",
    ".txt", ".dat", ".tab", ".arff", ".data", ".conll", ".ann", ".pdf",
    ".ttl", ".cypher", ".pt", ".wav", ".mp3", ".zip", ".gz", ".bz2", ".tar", ".tgz",
}
NON_DATA_NAMES = {
    "readme.md", "license", "license.txt", "license.md", "requirements.txt",
    "cmakelists.txt", "package.json", "tsconfig.json", "pyproject.toml",
    "sha256sums.txt", ".gitattributes", ".gitignore", "attribution.md",
}


def inspect_file_head(p: Path) -> str:
    try:
        raw = p.read_bytes()[:400]
    except Exception as exc:
        return f"READ_ERR:{exc}"
    if b"version https://git-lfs.github.com/spec/v1" in raw:
        return "GIT_LFS_POINTER"
    if b"618 jwt:expired" in raw:
        return "JWT_EXPIRED_ERROR"
    low = raw.lower()
    if p.suffix.lower() == ".xml" and low.lstrip().startswith(b"<?xml"):
        return "OK"
    if (b"<html" in low or b"<!doctype html" in low) and p.suffix.lower() not in (".html", ".htm"):
        return "HTML_ERROR_PAGE"
    return "OK"


def audit_one(row: dict[str, str]) -> dict[str, Any]:
    did = row["dataset_id"]
    lp = Path(row["local_path"])
    ext_dir = REPO_ROOT / "03_extracted" / did

    raw_files = [
        p for p in lp.rglob("*")
        if p.is_file() and ".git" not in p.parts and ".cache" not in p.parts and not p.name.startswith("_")
    ] if lp.exists() else []

    ext_files = [
        p for p in ext_dir.rglob("*")
        if p.is_file() and ".git" not in p.parts and ".cache" not in p.parts and not p.name.startswith("_")
    ] if ext_dir.exists() else []

    # Check data files in extracted (or raw if uncompressed)
    inspect_pool = ext_files if ext_files else raw_files
    data_files = []
    code_only_files = []
    bad_files = []
    part_files = [p.name for p in raw_files if p.name.endswith(".part")]

    for p in inspect_pool:
        if p.name.lower() in NON_DATA_NAMES:
            continue
        ext = p.suffix.lower()
        sz = p.stat().st_size
        if ext in (".py", ".js", ".ts", ".sh", ".bat", ".md", ".yml", ".yaml", ".ini", ".cfg", ".toml", ".ipynb", ".R", ".java", ".c", ".cpp"):
            code_only_files.append(p.name)
            continue
        # DDXPlus extracted files have no extension (release_train_patients etc.)
        is_data_ext = ext in DATA_EXTS or (ext == "" and sz > 10_000)
        if is_data_ext:
            flag = inspect_file_head(p) if ext not in (".zip", ".gz", ".bz2", ".tar", ".tgz", ".parquet", ".xlsx", ".xls", ".xpt", ".pdf", ".wav", ".pt", ".pkl", ".pk", ".pickle") else "OK"
            if flag != "OK":
                bad_files.append({"file": str(p.relative_to(REPO_ROOT)), "issue": flag, "size": sz})
            elif sz == 0:
                bad_files.append({"file": str(p.relative_to(REPO_ROOT)), "issue": "EMPTY_FILE", "size": 0})
            else:
                data_files.append({"file": p.name, "size": sz, "ext": ext or "no_ext"})

    # Also test zip integrity on raw zips
    zip_errors = []
    for p in raw_files:
        if p.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(p, "r") as zf:
                    bad = zf.testzip()
                    if bad is not None:
                        zip_errors.append(f"{p.name}:{bad}")
            except Exception as exc:
                zip_errors.append(f"{p.name}:{exc}")

    total_data_bytes = sum(x["size"] for x in data_files)
    if bad_files or zip_errors or part_files:
        verdict = "ISSUES_FOUND"
    elif len(data_files) == 0 or total_data_bytes == 0:
        verdict = "CODE_OR_DOCS_ONLY_NO_MEDICAL_DATA"
    else:
        verdict = "VERIFIED_MEDICAL_DATA_PRESENT"

    return {
        "dataset_id": did,
        "registry_status": row["download_status"],
        "raw_file_count": len(raw_files),
        "extracted_file_count": len(ext_files),
        "usable_data_file_count": len(data_files),
        "usable_data_bytes": total_data_bytes,
        "code_file_count": len(code_only_files),
        "bad_files": bad_files[:10],
        "zip_errors": zip_errors,
        "part_files": part_files,
        "verdict": verdict,
        "sample_data_files": data_files[:8],
    }


def main() -> None:
    with REG_PATH.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    results = []
    for r in rows:
        if r["download_status"] in ("DOWNLOADED_AND_VERIFIED", "PARTIALLY_DOWNLOADED"):
            results.append(audit_one(r))

    from collections import Counter
    summary = dict(Counter(x["verdict"] for x in results))
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"summary": summary, "datasets": results}, indent=2), encoding="utf-8")
    print("PHYSICAL_AUDIT_SUMMARY:", summary)
    for x in results:
        if x["verdict"] != "VERIFIED_MEDICAL_DATA_PRESENT":
            print("  FLAG:", x["dataset_id"], "->", x["verdict"], "data_bytes=", x["usable_data_bytes"], "code_files=", x["code_file_count"], "bad=", x["bad_files"], "zip_err=", x["zip_errors"])


if __name__ == "__main__":
    main()
