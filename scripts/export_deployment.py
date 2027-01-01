"""Deterministic allowlisted deployment exporter with secret and restricted-data scanning."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
FORBIDDEN_SUFFIXES = {".env", ".pem", ".key", ".db", ".sqlite", ".sqlite3", ".duckdb", ".parquet", ".safetensors", ".onnx", ".wav", ".flac", ".pyc"}
TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".yaml", ".yml", ".md", ".txt", ".html", ".css", ".toml", ".bat", ".example"}


def scan_file(path: Path) -> list[str]:
    issues: list[str] = []
    if path.suffix.lower() in FORBIDDEN_SUFFIXES and not path.name.endswith(".example"):
        issues.append(f"forbidden_suffix:{path.name}")
    if path.suffix.lower() in TEXT_SUFFIXES and path.stat().st_size < 2_000_000:
        txt = path.read_text(encoding="utf-8", errors="ignore")
        for pat in SECRET_PATTERNS:
            if pat.search(txt):
                issues.append(f"secret_pattern:{pat.pattern[:20]}")
    return issues


def export_tree(name: str, files: list[Path], out_dir: Path) -> dict:
    dest = out_dir / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    scan_issues = []
    total_bytes = 0
    for src in sorted(set(files)):
        if not src.is_file():
            continue
        rel = src.relative_to(ROOT)
        hits = scan_file(src)
        if hits:
            scan_issues.append({"file": rel.as_posix(), "issues": hits})
            continue
        dst = dest / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        total_bytes += src.stat().st_size
    if scan_issues:
        raise RuntimeError(f"Export {name} blocked by safety scan: {scan_issues[:5]}")
    return {"export": name, "files": len(list(p for p in dest.rglob("*") if p.is_file())), "bytes": total_bytes, "scan_clean": True}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "releases" / "9.2.0" / "exports")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # 1. Vercel frontend export
    vercel_files = [
        p for p in (ROOT / "frontend").rglob("*")
        if p.is_file()
        and not {"node_modules", "dist", "test-results", "playwright-report", "e2e", "scripts"}.intersection(p.relative_to(ROOT / "frontend").parts)
        and p.name != ".env"
    ]
    vercel_files += [p for p in (ROOT / "deployment/vercel").glob("*") if p.is_file()]

    # 2. Render Cloud Lite export (strictly minimal!)
    render_files = [
        ROOT / "backend/__init__.py",
        ROOT / "backend/app/__init__.py",
        ROOT / "backend/app/system/__init__.py",
        ROOT / "backend/app/system/capabilities.py",
        ROOT / "backend/cloud_lite/__init__.py",
        ROOT / "backend/cloud_lite/demo_model.py",
        ROOT / "backend/cloud_lite/app.py",
        ROOT / "deployment/render/render.yaml",
        ROOT / "deployment/render/Dockerfile",
        ROOT / "deployment/render/.dockerignore",
        ROOT / "deployment/render/requirements-cloud-lite.txt",
        ROOT / "deployment/render/.env.example",
        ROOT / "deployment/render/README.md",
        ROOT / "LICENSE",
    ]

    # 3. Local Companion export
    companion_files = [
        p for p in (ROOT / "companion").rglob("*.py")
    ] + [
        ROOT / "backend/app/system/__init__.py",
        ROOT / "backend/app/system/capabilities.py",
        ROOT / "Start-SympAkin.bat",
        ROOT / "scripts/launch_sympakin.py",
        ROOT / "deployment/local/first-run-check.bat",
        ROOT / "LICENSE",
    ]

    # 4. Public Documentation export (canonical documentation/README.md + guides/ + architecture/ + reference/ + research/ + curated screenshots only!)
    doc_files = [ROOT / "README.md", ROOT / "LICENSE", ROOT / "CHANGELOG.md", ROOT / "CITATION.cff", ROOT / "documentation/README.md"]
    for sub in ("guides", "architecture", "reference", "research"):
        sd = ROOT / "documentation" / sub
        if sd.is_dir():
            doc_files.extend(p for p in sd.rglob("*.md") if p.is_file())
    ss_dir = ROOT / "documentation/assets/screenshots"
    if ss_dir.is_dir():
        doc_files.extend(p for p in ss_dir.glob("*.png") if p.is_file())

    # 5. Clean unified public GitHub monorepo export (allowlisted, zero datasets/weights/venvs/.git!)
    pub_files = [
        ROOT / "README.md",
        ROOT / "LICENSE",
        ROOT / "CHANGELOG.md",
        ROOT / "CITATION.cff",
        ROOT / "SECURITY.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / ".gitignore",
    ] + vercel_files + render_files + companion_files + [
        ROOT / "backend/tests/test_v9_2_hybrid_and_pairing.py",
    ] + doc_files

    results = [
        export_tree("vercel-frontend", vercel_files, args.output),
        export_tree("render-cloud-lite", render_files, args.output),
        export_tree("local-companion", companion_files, args.output),
        export_tree("public-docs", doc_files, args.output),
        export_tree("public-github-repo", pub_files, args.output),
    ]
    # Add GitHub Actions CI workflow into public-github-repo/.github/workflows/ci.yml
    ci_src = ROOT / "deployment/github/ci.yml"
    if ci_src.is_file():
        ci_dst = args.output / "public-github-repo/.github/workflows/ci.yml"
        ci_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ci_src, ci_dst)
    report = {"output_dir": str(args.output), "exports": results, "all_scans_clean": all(r["scan_clean"] for r in results)}
    (args.output / "EXPORT_REPORT.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
