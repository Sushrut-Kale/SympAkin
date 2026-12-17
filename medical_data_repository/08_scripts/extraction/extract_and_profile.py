"""Safe archive extraction into 03_extracted/ and automated dataset profiling."""

from __future__ import annotations

import csv
import gzip
import json
import shutil
import tarfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REGISTRY_DIR = REPO_ROOT / "01_registry"
EXTRACTED_DIR = REPO_ROOT / "03_extracted"
PROFILES_DIR = REPO_ROOT / "06_quality_reports" / "dataset_profiles"


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            target = (dest_dir / member.filename).resolve()
            if not str(target).startswith(str(dest_resolved)):
                raise RuntimeError(f"Blocked unsafe zip path: {member.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                with zf.open(member, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            extracted.append(target)
    return extracted


def safe_extract_tar(tar_path: Path, dest_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    dest_resolved = dest_dir.resolve()
    with tarfile.open(tar_path, "r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            target = (dest_dir / member.name).resolve()
            if not str(target).startswith(str(dest_resolved)):
                raise RuntimeError(f"Blocked unsafe tar path: {member.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                src = tf.extractfile(member)
                if src is not None:
                    with src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
            extracted.append(target)
    return extracted


def safe_extract_gz(gz_path: Path, dest_dir: Path) -> Path:
    out_name = gz_path.name[:-3] if gz_path.name.endswith(".gz") else gz_path.name + ".out"
    magic = gz_path.read_bytes()[:6]
    if not magic.startswith(b"\x1f\x8b"):
        if magic.lstrip().startswith(b"<?xml") and not out_name.endswith(".xml"):
            out_name += ".xml"
        target = dest_dir / out_name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gz_path, target)
        return target
    target = dest_dir / out_name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with gzip.open(gz_path, "rb") as src, target.open("wb") as dst:
            shutil.copyfileobj(src, dst)
    return target


def extract_dataset_archives(dataset_id: str, raw_dir: Path) -> Path:
    out_dir = EXTRACTED_DIR / dataset_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # Skip giant openfda partitions bulk extraction until needed; inspect metadata & sample cleanly
    for p in sorted(raw_dir.rglob("*")):
        if not p.is_file() or ".git" in p.parts or p.name.startswith("_"):
            continue
        lname = p.name.lower()
        rel = p.relative_to(raw_dir)
        try:
            if lname.endswith(".zip"):
                if dataset_id == "openfda_drug_labels" and "partitions" in p.parts:
                    continue
                safe_extract_zip(p, out_dir / rel.parent / p.stem)
            elif lname.endswith((".tar.gz", ".tgz", ".tar")):
                safe_extract_tar(p, out_dir / rel.parent / p.stem.replace(".tar", ""))
            elif lname.endswith(".gz") and not lname.endswith(".tar.gz"):
                safe_extract_gz(p, out_dir / rel.parent)
            else:
                target = out_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(p, target)
        except Exception as exc:
            err_log = out_dir / "_extraction_errors.txt"
            with err_log.open("a", encoding="utf-8") as ef:
                ef.write(f"{p}: {exc}\n")

    return out_dir


def profile_tabular_or_json(file_path: Path) -> dict[str, Any]:
    suffix = file_path.suffix.lower()
    info: dict[str, Any] = {
        "file": file_path.name,
        "size_bytes": file_path.stat().st_size,
        "format": suffix.lstrip("."),
    }
    try:
        if suffix == ".parquet":
            pf = pq.ParquetFile(file_path)
            info["rows"] = pf.metadata.num_rows
            info["columns"] = pf.schema_arrow.names
            info["num_columns"] = len(pf.schema_arrow.names)
        elif suffix in (".csv", ".tsv"):
            sep = "\t" if suffix == ".tsv" else ","
            df = pd.read_csv(file_path, sep=sep, nrows=5000, low_memory=False, on_bad_lines="skip")
            # Fast line count
            with file_path.open("rb") as f:
                line_count = sum(1 for _ in f) - 1
            info["rows"] = max(line_count, len(df))
            info["columns"] = list(df.columns)
            info["num_columns"] = len(df.columns)
            info["null_counts_sample"] = {str(k): int(v) for k, v in df.isna().sum().to_dict().items() if v > 0}
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(file_path, nrows=5000)
            info["rows"] = len(df)
            info["columns"] = list(df.columns)
            info["num_columns"] = len(df.columns)
        elif suffix == ".jsonl":
            cnt = 0
            keys: set[str] = set()
            with file_path.open("r", encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f):
                    if line.strip():
                        cnt += 1
                        if i < 50:
                            obj = json.loads(line)
                            if isinstance(obj, dict):
                                keys.update(obj.keys())
            info["rows"] = cnt
            info["columns"] = sorted(keys)
            info["num_columns"] = len(keys)
        elif suffix == ".json":
            if file_path.stat().st_size <= 150 * 1024 * 1024:
                data = json.loads(file_path.read_text(encoding="utf-8", errors="replace"))
                if isinstance(data, list):
                    info["rows"] = len(data)
                    if data and isinstance(data[0], dict):
                        info["columns"] = sorted(data[0].keys())
                elif isinstance(data, dict):
                    info["rows"] = len(data)
                    info["top_keys"] = list(data.keys())[:20]
    except Exception as exc:
        info["profile_error"] = str(exc)[:200]
    return info


def profile_dataset(row: dict[str, str], ext_dir: Path) -> dict[str, Any]:
    did = row["dataset_id"]
    all_files = [p for p in sorted(ext_dir.rglob("*")) if p.is_file() and not p.name.startswith("_")]
    ext_counts = Counter(p.suffix.lower().lstrip(".") or "no_ext" for p in all_files)
    total_ext_bytes = sum(p.stat().st_size for p in all_files)

    data_files = [
        p
        for p in all_files
        if p.suffix.lower() in (".parquet", ".csv", ".tsv", ".json", ".jsonl", ".xlsx", ".xls", ".obo", ".owl", ".xml", ".txt", ".hpoa")
    ]
    # Profile up to 30 key data files per dataset
    file_profiles = [profile_tabular_or_json(p) for p in data_files[:30]]
    total_rows = sum(fp.get("rows", 0) for fp in file_profiles if isinstance(fp.get("rows"), int))

    profile = {
        "dataset_id": did,
        "canonical_name": row["canonical_dataset_name"],
        "license": row["license"],
        "data_origin": row["data_origin"],
        "total_extracted_files": len(all_files),
        "total_extracted_bytes": total_ext_bytes,
        "file_extension_counts": dict(ext_counts),
        "profiled_data_files": file_profiles,
        "observed_total_rows_in_profiled_files": total_rows,
    }
    (PROFILES_DIR / f"{did}_profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return profile


def main() -> None:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    with (REGISTRY_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    extracted_summary = {}
    for row in rows:
        did = row["dataset_id"]
        if row["download_status"] not in ("DOWNLOADED_AND_VERIFIED", "PARTIALLY_DOWNLOADED"):
            continue
        raw_path = Path(row["local_path"])
        if not raw_path.exists():
            continue
        print(f"[EXTRACT+PROFILE] {did} ...", flush=True)
        ext_dir = extract_dataset_archives(did, raw_path)
        prof = profile_dataset(row, ext_dir)
        extracted_summary[did] = {
            "files": prof["total_extracted_files"],
            "bytes": prof["total_extracted_bytes"],
            "rows": prof["observed_total_rows_in_profiled_files"],
        }
        if prof["observed_total_rows_in_profiled_files"] > 0 and row["number_of_records"] in ("NULL", "NOT_REPORTED"):
            row["number_of_records"] = str(prof["observed_total_rows_in_profiled_files"])
        row["processing_status"] = "EXTRACTED_AND_PROFILED"
        row["quality_status"] = "PROFILED"

    # Update registry
    fieldnames = list(rows[0].keys())
    with (REGISTRY_DIR / "master_dataset_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    (PROFILES_DIR / "_all_profiles_summary.json").write_text(
        json.dumps(extracted_summary, indent=2), encoding="utf-8"
    )
    print(f"Extracted and profiled {len(extracted_summary)} datasets.")


if __name__ == "__main__":
    main()
