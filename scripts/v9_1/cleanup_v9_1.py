"""V9.1 Deep Repository Inventory, Verified Historical Archival, Safe Cleanup & Storage Report."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_V91 = ROOT / "documentation" / "v9_1"
ARCHIVE_ROOT = Path(r"S:\SympAkin-Archive")
DOC_V91.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def disk_free_gb(drive: str = "S:\\") -> float:
    return round(shutil.disk_usage(drive).free / (1024**3), 3)


def inventory(out_name: str) -> dict:
    total_files = 0
    total_dirs = 0
    total_bytes = 0
    top = defaultdict(lambda: {"files": 0, "bytes": 0})
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dp = Path(dirpath)
        total_dirs += len(dirnames)
        rel = dp.relative_to(ROOT)
        top_key = rel.parts[0] if rel.parts else "."
        for fn in filenames:
            fp = dp / fn
            try:
                sz = fp.stat().st_size
            except OSError:
                continue
            total_files += 1
            total_bytes += sz
            top[top_key]["files"] += 1
            top[top_key]["bytes"] += sz
    data = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": total_files,
        "total_dirs": total_dirs,
        "total_bytes": total_bytes,
        "total_gb": round(total_bytes / (1024**3), 3),
        "s_drive_free_gb": disk_free_gb("S:\\"),
        "top_level": {k: {"files": v["files"], "gb": round(v["bytes"] / (1024**3), 3)} for k, v in sorted(top.items(), key=lambda kv: kv[1]["bytes"], reverse=True)},
    }
    (DOC_V91 / out_name).write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def main() -> None:
    before = inventory("CLEANUP_BEFORE_INVENTORY.json")

    archived_rows = []
    deleted_rows = []

    # 1. Archive unique historical media & V9.0 docs/manifests (not redundant 3GB Model-Pack.zip)
    archive_pairs = [
        ("artifacts/digital_human_v7_0_b/recordings", "historical-media/digital_human_v7_0_b/recordings"),
        ("artifacts/digital_human_v7_0_b/screenshots", "historical-media/digital_human_v7_0_b/screenshots"),
        ("artifacts/frontend_v6_0_b/recordings", "historical-media/frontend_v6_0_b/recordings"),
        ("artifacts/frontend_v6_0_c/recordings", "historical-media/frontend_v6_0_c/recordings"),
        ("artifacts/frontend_v6_0_c/screenshots", "historical-media/frontend_v6_0_c/screenshots"),
        ("artifacts/system_v8_0/screenshots", "historical-media/system_v8_0/screenshots"),
        ("artifacts/voice_v7_0_a/recordings", "historical-media/voice_v7_0_a/recordings"),
        ("releases/v9.0.0/SympAkin-Final-Demo.webm", "previous-releases/v9.0.0/SympAkin-Final-Demo.webm"),
        ("releases/v9.0.0/RELEASE_STAGING_REPORT_V9_0.json", "previous-releases/v9.0.0/RELEASE_STAGING_REPORT_V9_0.json"),
        ("releases/v9.0.0/SHA256SUMS.txt", "previous-releases/v9.0.0/SHA256SUMS.txt"),
    ]
    for src_rel, arch_rel in archive_pairs:
        src = ROOT / src_rel
        if not src.exists():
            continue
        files = [src] if src.is_file() else [f for f in src.rglob("*") if f.is_file()]
        for fp in files:
            rel_inside = fp.relative_to(src).as_posix() if src.is_dir() else ""
            dst = ARCHIVE_ROOT / arch_rel / rel_inside if rel_inside else ARCHIVE_ROOT / arch_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fp, dst)
            h_s = sha256_file(fp)
            h_d = sha256_file(dst)
            if h_s != h_d:
                raise RuntimeError(f"Archive checksum mismatch: {fp}")
            archived_rows.append([str(fp.relative_to(ROOT)).replace("\\", "/"), str(dst), fp.stat().st_size, h_s])

    # Write ARCHIVED_FILES_MANIFEST.csv
    with (DOC_V91 / "ARCHIVED_FILES_MANIFEST.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source_path", "archive_path", "bytes", "sha256"])
        w.writerows(archived_rows)

    # 2. Delete verified archived historical media, superseded V9.0 release staging, and temp/cache clutter
    delete_dirs = [
        ("artifacts/digital_human_v7_0_b/recordings", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/digital_human_v7_0_b/screenshots", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/frontend_v6_0_b/recordings", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/frontend_v6_0_c/recordings", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/frontend_v6_0_c/screenshots", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/system_v8_0/screenshots", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/voice_v7_0_a/recordings", "ARCHIVE_HISTORICAL_VERIFIED"),
        ("artifacts/v9_0/video_raw", "DELETE_DUPLICATE_RAW_VIDEO"),
        ("artifacts/v9_0/doc_html", "DELETE_REGENERABLE_HTML_TMP"),
        ("releases/v9.0.0", "DELETE_SUPERSEDED_V9_0_RELEASE_STAGING"),
    ]
    for rel, reason in delete_dirs:
        p = ROOT / rel
        if p.exists():
            for fp in p.rglob("*"):
                if fp.is_file():
                    deleted_rows.append([str(fp.relative_to(ROOT)).replace("\\", "/"), fp.stat().st_size, reason])
            shutil.rmtree(p, ignore_errors=True)

    # Clean __pycache__, .pytest_cache, .coverage outside .venv* and node_modules
    for dirpath, dirnames, _ in os.walk(ROOT):
        dp = Path(dirpath)
        rel = dp.relative_to(ROOT)
        if any(part.startswith(".venv") or part in ("node_modules", ".git") for part in rel.parts):
            continue
        for d in list(dirnames):
            if d in ("__pycache__", ".pytest_cache"):
                t = dp / d
                for fp in t.rglob("*"):
                    if fp.is_file():
                        deleted_rows.append([str(fp.relative_to(ROOT)).replace("\\", "/"), fp.stat().st_size, "DELETE_REGENERABLE_CACHE"])
                shutil.rmtree(t, ignore_errors=True)
                dirnames.remove(d)
    cov = ROOT / ".coverage"
    if cov.is_file():
        deleted_rows.append([".coverage", cov.stat().st_size, "DELETE_REGENERABLE_COVERAGE"])
        cov.unlink()

    with (DOC_V91 / "DELETED_FILES_MANIFEST.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["relative_path", "bytes", "reason"])
        w.writerows(deleted_rows)

    # File classification summary registry
    cls_rows = [
        ("backend/app/**", "KEEP_RUNTIME", "Core FastAPI backend & reasoning engines"),
        ("ml/**", "KEEP_RUNTIME", "ML models, training & evaluation suites"),
        ("nlp/**", "KEEP_RUNTIME", "Offline medical NLP & dialogue"),
        ("voice/**", "KEEP_RUNTIME", "Offline ASR/TTS voice worker"),
        ("frontend/**", "KEEP_RUNTIME", "React/Three.js UI & 3D assets"),
        ("medical_data_repository/**", "KEEP_RESEARCH_DATA", "Protected V2 repository & registries"),
        ("artifacts/models/ddxplus_bayesian_eig_v3/**", "KEEP_RUNTIME", "Frozen V3.1 Bayesian/EIG weights"),
        ("artifacts/system_v8_0/models/asr/whisper-large-v3-turbo/**", "KEEP_RUNTIME", "Qualified EN ASR model"),
        ("artifacts/voice_v7_0_a/models/**", "KEEP_RUNTIME", "Kokoro TTS & Silero VAD models"),
        ("artifacts/multilingual_v7_1/models/**", "KEEP_RUNTIME", "Bol Marathi Q8, IndicTrans2 & MiniLM"),
        ("releases/v9.0.0/**", "DELETE_SUPERSEDED_V9_0_RELEASE_STAGING", "Superseded by V9.1.0; manifests archived"),
        ("artifacts/*/recordings|screenshots", "ARCHIVE_HISTORICAL", "Moved to S:/SympAkin-Archive with SHA-256"),
        ("__pycache__|*.pyc|.pytest_cache", "DELETE_REGENERABLE", "Regenerable Python caches"),
    ]
    with (DOC_V91 / "FILE_CLASSIFICATION_REGISTRY.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path_pattern", "classification", "rationale"])
        w.writerows(cls_rows)

    # Final directory tree (top 2 levels)
    tree_lines = ["SympAkin/"]
    for p in sorted(ROOT.iterdir()):
        if p.name in (".git", ".venv", ".venv_nlp", ".venv_voice", ".venv_mt", "node_modules"):
            tree_lines.append(f"├── {p.name}/ [env/vcs]")
        elif p.is_dir():
            tree_lines.append(f"├── {p.name}/")
            for sub in sorted(p.iterdir())[:15]:
                tree_lines.append(f"│   ├── {sub.name}{'/' if sub.is_dir() else ''}")
        else:
            tree_lines.append(f"├── {p.name}")
    (DOC_V91 / "FINAL_DIRECTORY_TREE.txt").write_text("\n".join(tree_lines) + "\n", encoding="utf-8")

    after = inventory("CLEANUP_AFTER_INVENTORY.json")
    deleted_bytes = sum(r[1] for r in deleted_rows)
    archived_bytes = sum(r[2] for r in archived_rows)
    red_pct = round(((before["total_bytes"] - after["total_bytes"]) / before["total_bytes"]) * 100.0, 3) if before["total_bytes"] else 0.0
    storage_rep = {
        "before_files": before["total_files"],
        "before_dirs": before["total_dirs"],
        "before_gb": before["total_gb"],
        "after_files": after["total_files"],
        "after_dirs": after["total_dirs"],
        "after_gb": after["total_gb"],
        "active_repo_reduction_percent": red_pct,
        "archived_files": len(archived_rows),
        "archived_mb": round(archived_bytes / (1024**2), 2),
        "deleted_files": len(deleted_rows),
        "deleted_mb": round(deleted_bytes / (1024**2), 2),
        "actual_s_drive_freed_gb": round(after["s_drive_free_gb"] - before["s_drive_free_gb"], 3),
    }
    (DOC_V91 / "STORAGE_OPTIMIZATION_REPORT.json").write_text(json.dumps(storage_rep, indent=2), encoding="utf-8")
    print(json.dumps(storage_rep, indent=2))


if __name__ == "__main__":
    main()
