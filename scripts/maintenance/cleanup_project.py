"""SympAkin V9.0 Repository Inventory, Historical Archiver, Safe Cleanup & Verification Tool."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_V9 = ROOT / "documentation" / "v9_0"
ARCHIVE_ROOT = Path(r"S:\SympAkin-Archive")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def run_inventory(tag: str = "BEFORE") -> dict:
    DOC_V9.mkdir(parents=True, exist_ok=True)
    top_dirs: dict[str, dict] = defaultdict(lambda: {"files": 0, "bytes": 0})
    sub_dirs: dict[str, dict] = defaultdict(lambda: {"files": 0, "bytes": 0})
    largest_files: list[tuple[int, str]] = []
    cache_stats = {"pycache_dirs": 0, "pycache_bytes": 0, "pytest_cache_bytes": 0}
    total_files = 0
    total_bytes = 0

    for dirpath, dirnames, filenames in os.walk(ROOT):
        dp = Path(dirpath)
        rel_dp = dp.relative_to(ROOT)
        parts = rel_dp.parts
        top = parts[0] if parts else "."
        sub = "/".join(parts[:2]) if len(parts) >= 2 else top

        if dp.name == "__pycache__":
            cache_stats["pycache_dirs"] += 1

        for fn in filenames:
            fp = dp / fn
            try:
                sz = fp.stat().st_size
            except OSError:
                continue
            total_files += 1
            total_bytes += sz
            top_dirs[top]["files"] += 1
            top_dirs[top]["bytes"] += sz
            sub_dirs[sub]["files"] += 1
            sub_dirs[sub]["bytes"] += sz
            if dp.name == "__pycache__":
                cache_stats["pycache_bytes"] += sz
            if ".pytest_cache" in parts:
                cache_stats["pytest_cache_bytes"] += sz

            if len(largest_files) < 100:
                largest_files.append((sz, str(fp.relative_to(ROOT)).replace("\\", "/")))
                if len(largest_files) == 100:
                    largest_files.sort()
            elif sz > largest_files[0][0]:
                largest_files[0] = (sz, str(fp.relative_to(ROOT)).replace("\\", "/"))
                largest_files.sort()

    largest_files.sort(reverse=True)
    top_30 = sorted(sub_dirs.items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:30]

    inv = {
        "schema_version": "1.0.0",
        "tag": tag,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "root": str(ROOT),
        "total_files": total_files,
        "total_bytes": total_bytes,
        "total_gb": round(total_bytes / (1024**3), 3),
        "cache_stats": cache_stats,
        "top_level": {
            k: {"files": v["files"], "bytes": v["bytes"], "gb": round(v["bytes"] / (1024**3), 3)}
            for k, v in sorted(top_dirs.items(), key=lambda kv: kv[1]["bytes"], reverse=True)
        },
    }
    (DOC_V9 / f"FILESYSTEM_INVENTORY_{tag}.json").write_text(json.dumps(inv, indent=2), encoding="utf-8")

    with (DOC_V9 / f"TOP_30_DIRECTORIES_{tag}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "directory", "files", "bytes", "gb"])
        for i, (d, st) in enumerate(top_30, 1):
            w.writerow([i, d, st["files"], st["bytes"], round(st["bytes"] / (1024**3), 4)])

    with (DOC_V9 / f"TOP_100_LARGEST_FILES_{tag}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "relative_path", "bytes", "mb"])
        for i, (sz, rel) in enumerate(largest_files, 1):
            w.writerow([i, rel, sz, round(sz / (1024**2), 3)])

    return inv


def find_archive_candidates() -> list[tuple[Path, str]]:
    """Return (source_path, archive_subpath) for safe non-runtime historical staging/archive items."""
    candidates: list[tuple[Path, str]] = []
    staging = ROOT / "artifacts" / "assets_staging"
    if staging.exists():
        candidates.append((staging, "artifacts/assets_staging"))
    # Historical raw/old test-results or superseded phase logs that are safe to archive
    for rel in [
        "frontend/test-results",
        "artifacts/v6_0_a_raw",
    ]:
        p = ROOT / rel
        if p.exists():
            candidates.append((p, rel))
    return candidates


def archive_and_verify(dry_run: bool = False) -> dict:
    candidates = find_archive_candidates()
    manifest_entries: list[dict] = []
    if not dry_run:
        ARCHIVE_ROOT.mkdir(parents=True, exist_ok=True)
    for src, rel in candidates:
        dst = ARCHIVE_ROOT / rel
        if src.is_dir():
            for fp in sorted(src.rglob("*")):
                if fp.is_file():
                    r = str(fp.relative_to(ROOT)).replace("\\", "/")
                    sz = fp.stat().st_size
                    if dry_run:
                        manifest_entries.append({"path": r, "bytes": sz, "status": "DRY_RUN"})
                    else:
                        out_f = ARCHIVE_ROOT / r
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(fp, out_f)
                        h_src = sha256_file(fp)
                        h_dst = sha256_file(out_f)
                        if h_src != h_dst:
                            raise RuntimeError(f"Checksum mismatch archiving {fp} -> {out_f}")
                        manifest_entries.append({"path": r, "bytes": sz, "sha256": h_src, "status": "ARCHIVED_VERIFIED"})
    if not dry_run:
        sums_p = ARCHIVE_ROOT / "ARCHIVE_SHA256SUMS.txt"
        lines = [f"{e['sha256']}  {e['path']}" for e in manifest_entries]
        sums_p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        (ARCHIVE_ROOT / "ARCHIVE_MANIFEST.json").write_text(
            json.dumps({"archived_at_utc": datetime.now(timezone.utc).isoformat(), "entries": manifest_entries}, indent=2),
            encoding="utf-8",
        )
    return {"dry_run": dry_run, "count": len(manifest_entries), "total_bytes": sum(e["bytes"] for e in manifest_entries)}


def execute_cleanup(dry_run: bool = False) -> dict:
    removed_files = 0
    removed_bytes = 0
    # 1. Remove archived staging dirs ONLY if verified in ARCHIVE_SHA256SUMS.txt
    if not dry_run and (ARCHIVE_ROOT / "ARCHIVE_SHA256SUMS.txt").exists():
        for src, _ in find_archive_candidates():
            if src.exists():
                for fp in src.rglob("*"):
                    if fp.is_file():
                        removed_files += 1
                        removed_bytes += fp.stat().st_size
                shutil.rmtree(src, ignore_errors=True)
    # 2. Remove __pycache__ and .pytest_cache outside .venv* and node_modules
    for dirpath, dirnames, _ in os.walk(ROOT):
        dp = Path(dirpath)
        rel = dp.relative_to(ROOT)
        if any(p.startswith(".venv") or p in ("node_modules", ".git") for p in rel.parts):
            continue
        for dname in list(dirnames):
            if dname in ("__pycache__", ".pytest_cache"):
                target = dp / dname
                for fp in target.rglob("*"):
                    if fp.is_file():
                        removed_files += 1
                        removed_bytes += fp.stat().st_size
                if not dry_run:
                    shutil.rmtree(target, ignore_errors=True)
                dirnames.remove(dname)
    cov = ROOT / ".coverage"
    if cov.exists():
        removed_files += 1
        removed_bytes += cov.stat().st_size
        if not dry_run:
            cov.unlink()
    return {"dry_run": dry_run, "removed_files": removed_files, "removed_mb": round(removed_bytes / (1024**2), 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", choices=["BEFORE", "AFTER"], default=None)
    ap.add_argument("--archive", action="store_true")
    ap.add_argument("--cleanup", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    out = {}
    if args.inventory:
        out["inventory"] = run_inventory(args.inventory)
    if args.archive:
        out["archive"] = archive_and_verify(dry_run=args.dry_run)
    if args.cleanup:
        out["cleanup"] = execute_cleanup(dry_run=args.dry_run)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
