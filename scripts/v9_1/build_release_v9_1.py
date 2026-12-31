"""Build SympAkin V9.1.0 Final Controlled Research Release under releases/v9.1.0/."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REL_DIR = ROOT / "releases" / "v9.1.0"
APP_DIR = REL_DIR / "application"
DEV_DIR = REL_DIR / "developer"
LIC_DIR = REL_DIR / "licenses"
EVID_DIR = REL_DIR / "evidence"
PORTABLE_NAME = "SympAkin-9.1.0-Research-Portable-Windows"
PORTABLE_STAGE = APP_DIR / PORTABLE_NAME


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def copy_tree_filtered(src: Path, dst: Path, ignore_names: set[str] | None = None) -> int:
    ignore_names = ignore_names or {"__pycache__", ".pytest_cache", "node_modules", ".git"}
    count = 0
    if not src.exists():
        return 0
    for dirpath, dirnames, filenames in os.walk(src):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in ignore_names]
        rel = dp.relative_to(src)
        out_dir = dst / rel
        out_dir.mkdir(parents=True, exist_ok=True)
        for fn in filenames:
            if fn.endswith((".pyc", ".pyo")):
                continue
            shutil.copy2(dp / fn, out_dir / fn)
            count += 1
    return count


def zip_directory(src_dir: Path, zip_path: Path, base_in_zip: str) -> dict:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    files_added = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fp in sorted(src_dir.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(src_dir).as_posix()
                zf.write(fp, f"{base_in_zip}/{rel}")
                files_added += 1
    return {"zip_path": str(zip_path), "files": files_added, "bytes": zip_path.stat().st_size, "sha256": sha256_file(zip_path)}


def write_licenses(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for src_name, dst_name in [
        ("documentation/v9_1/DISTRIBUTION_ALLOWLIST.json", "DISTRIBUTION_ALLOWLIST.json"),
        ("documentation/v9_1/FINAL_LICENSE_REGISTRY.csv", "FINAL_LICENSE_REGISTRY.csv"),
        ("documentation/v9_1/FINAL_SBOM.json", "FINAL_SBOM.json"),
        ("LICENSE", "LICENSE"),
    ]:
        sp = ROOT / src_name
        if sp.is_file():
            shutil.copy2(sp, target / dst_name)
    (target / "CLINICAL_DISCLAIMER.txt").write_text(
        "SYMPAKIN V9.1.0 — FINAL CONTROLLED RESEARCH RELEASE\n"
        "Research and educational decision-support prototype only.\n"
        "NOT a licensed physician, NOT a medical device, and NOT clinically validated.\n"
        "Clinical blockers GATE_57, GATE_58, and GATE_59 remain OPEN.\n",
        encoding="utf-8",
    )
    (target / "GPL_SOURCE_OFFER.txt").write_text(
        "Edition A excludes GPL-3.0 binaries (espeak-ng, espeakng-loader, phonemizer, piper-tts).\n"
        "Optional Edition B voice phonemization components carry GPL-3.0; upstream source is available under GPL-3.0.\n",
        encoding="utf-8",
    )


def main() -> None:
    for d in (APP_DIR, DEV_DIR, LIC_DIR, EVID_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if PORTABLE_STAGE.exists():
        shutil.rmtree(PORTABLE_STAGE)
    PORTABLE_STAGE.mkdir(parents=True, exist_ok=True)

    for fn in ["Start-SympAkin.bat", "pyproject.toml", "requirements_v3_1.lock.txt", ".env.example", "LICENSE", "CITATION.cff", "CHANGELOG.md"]:
        sf = ROOT / fn
        if sf.is_file():
            shutil.copy2(sf, PORTABLE_STAGE / fn)
    (PORTABLE_STAGE / "scripts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "scripts" / "launch_sympakin.py", PORTABLE_STAGE / "scripts" / "launch_sympakin.py")
    copy_tree_filtered(ROOT / "configs", PORTABLE_STAGE / "configs")

    for pkg in ["backend", "ml", "voice"]:
        copy_tree_filtered(ROOT / pkg, PORTABLE_STAGE / pkg, ignore_names={"__pycache__", ".pytest_cache", "tests"})
    copy_tree_filtered(ROOT / "nlp", PORTABLE_STAGE / "nlp", ignore_names={"__pycache__", ".pytest_cache", "tests", "data", "checkpoints_old"})
    term_src = ROOT / "nlp" / "data" / "terminology"
    term_dst = PORTABLE_STAGE / "nlp" / "data" / "terminology"
    if term_src.is_dir():
        term_dst.mkdir(parents=True, exist_ok=True)
        for fp in term_src.iterdir():
            if fp.is_file() and fp.suffix in (".parquet", ".json"):
                shutil.copy2(fp, term_dst / fp.name)

    copy_tree_filtered(ROOT / "frontend" / "dist", PORTABLE_STAGE / "frontend" / "dist")
    for rel in [
        "artifacts/models/ddxplus_bayesian_eig_v3",
        "artifacts/association_v5_0_b",
        "artifacts/probabilistic_v5_0_c",
        "artifacts/multi_engine_v5_0_d",
        "artifacts/reasoning_v5_0_a",
        "artifacts/snapshot_v2_frozen",
        "artifacts/multilingual_v7_1/indexes",
        "artifacts/system_v8_0/indexes",
    ]:
        copy_tree_filtered(ROOT / rel, PORTABLE_STAGE / rel)
    for rf in [
        "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json",
        "artifacts/system_v8_0/evaluation/asr_independent_evaluation.json",
    ]:
        sf = ROOT / rf
        if sf.is_file():
            df = PORTABLE_STAGE / rf
            df.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sf, df)

    write_licenses(PORTABLE_STAGE / "licenses")
    write_licenses(LIC_DIR)

    man_dir = PORTABLE_STAGE / "manifests"
    man_dir.mkdir(parents=True, exist_ok=True)
    sums = []
    fcount = 0
    tbytes = 0
    for fp in sorted(PORTABLE_STAGE.rglob("*")):
        if fp.is_file() and fp.parent != man_dir:
            rel = fp.relative_to(PORTABLE_STAGE).as_posix()
            sums.append(f"{sha256_file(fp)}  {rel}")
            fcount += 1
            tbytes += fp.stat().st_size
    (man_dir / "PORTABLE_SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    (man_dir / "RELEASE_MANIFEST.json").write_text(json.dumps({
        "release_id": "SYMPAKIN_V9_1_0_FINAL_RESEARCH",
        "version": "9.1.0",
        "edition": "Edition A — Standalone Portable Research Core (Permissive)",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": fcount,
        "total_bytes": tbytes,
        "offline_only": True,
        "default_rate_limit_per_minute": 120,
        "prerequisites": ["Python 3.11+ or 3.13+ with dependencies from requirements_v3_1.lock.txt", "Optional Edition B Model-Pack + GPL-3.0 eSpeak-NG for neural TTS"],
    }, indent=2), encoding="utf-8")

    port_zip = zip_directory(PORTABLE_STAGE, APP_DIR / f"{PORTABLE_NAME}.zip", PORTABLE_NAME)

    # Developer source zip
    src_stage = DEV_DIR / "_tmp_src"
    if src_stage.exists():
        shutil.rmtree(src_stage)
    src_stage.mkdir(parents=True, exist_ok=True)
    for fn in ["Start-SympAkin.bat", "pyproject.toml", "requirements_v3_1.lock.txt", "requirements_v4_0_c_train.lock.txt", ".env.example", ".gitignore", "LICENSE", "CITATION.cff", "CHANGELOG.md", "README.md"]:
        sf = ROOT / fn
        if sf.is_file():
            shutil.copy2(sf, src_stage / fn)
    for d in ["backend", "ml", "voice", "configs", "scripts"]:
        copy_tree_filtered(ROOT / d, src_stage / d)
    copy_tree_filtered(ROOT / "nlp", src_stage / "nlp", ignore_names={"__pycache__", ".pytest_cache", "data"})
    copy_tree_filtered(ROOT / "frontend" / "src", src_stage / "frontend" / "src")
    for fn in ["package.json", "package-lock.json", "tsconfig.json", "vite.config.ts", "index.html", "playwright.config.ts"]:
        sf = ROOT / "frontend" / fn
        if sf.is_file():
            (src_stage / "frontend").mkdir(parents=True, exist_ok=True)
            shutil.copy2(sf, src_stage / "frontend" / fn)
    write_licenses(src_stage / "licenses")
    dev_zip = zip_directory(src_stage, DEV_DIR / "SympAkin-9.1.0-Developer-Source.zip", "SympAkin-9.1.0-Developer-Source")
    shutil.rmtree(src_stage, ignore_errors=True)

    (REL_DIR / "RELEASE_NOTES.md").write_text(
        "# SympAkin V9.1.0 Final Controlled Research Release\n\n"
        "- **Release ID:** `SYMPAKIN_V9_1_0_FINAL_RESEARCH`\n"
        "- **Version:** `9.1.0`\n"
        "- **Application Package:** `application/SympAkin-9.1.0-Research-Portable-Windows.zip`\n"
        "- **Developer Package:** `developer/SympAkin-9.1.0-Developer-Source.zip`\n"
        "- **Clinical Blockers Preserved:** `GATE_57`, `GATE_58`, `GATE_59`\n"
        "- **Installer Blocker Preserved:** Windows `.exe` installer unavailable (Inno/NSIS/WiX absent + WDAC)\n",
        encoding="utf-8",
    )
    print(json.dumps({"portable_zip": port_zip, "developer_zip": dev_zip}, indent=2))


if __name__ == "__main__":
    main()
