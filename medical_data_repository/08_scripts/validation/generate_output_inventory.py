"""Generate machine-readable inventory of all standardized/integrated/export files with record counts, sizes, schemas, and SHA256 checksums, and update registry processing statuses."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REG_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"
EXP_DIR = REPO_ROOT / "11_exports"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_output_file(p: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": str(p.relative_to(REPO_ROOT)),
        "size_bytes": p.stat().st_size,
        "sha256": sha256_file(p),
        "format": p.suffix.lstrip(".").lower(),
    }
    if p.suffix.lower() == ".parquet":
        pf = pq.ParquetFile(p)
        info["row_count"] = int(pf.metadata.num_rows)
        info["schema"] = [{"name": f.name, "type": str(f.type)} for f in pf.schema_arrow]
    elif p.suffix.lower() == ".jsonl":
        with p.open("rb") as f:
            info["row_count"] = sum(1 for _ in f)
    return info


def main() -> None:
    targets = [
        REPO_ROOT / "04_standardized",
        REPO_ROOT / "05_integrated",
        REPO_ROOT / "07_documentation",
        REPO_ROOT / "11_exports",
    ]
    inventory = []
    for base in targets:
        for p in sorted(base.rglob("*")):
            if p.is_file():
                inventory.append(inspect_output_file(p))

    (EXP_DIR / "output_files_inventory.json").write_text(
        json.dumps({"total_files": len(inventory), "files": inventory}, indent=2),
        encoding="utf-8",
    )

    # Reconcile processing_status in master_dataset_registry.csv using FINAL_REPOSITORY_SUMMARY.json
    summary = json.loads((EXP_DIR / "FINAL_REPOSITORY_SUMMARY.json").read_text(encoding="utf-8"))
    std_ids = set(summary["standardization_coverage"]["standardized_dataset_ids"])

    with REG_PATH.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        did = r["dataset_id"]
        if did in std_ids:
            r["processing_status"] = "STANDARDIZED_AND_INTEGRATED"
            r["quality_status"] = "ASSESSED_AND_VALIDATED"
        elif r["download_status"] == "DOWNLOADED_AND_VERIFIED":
            r["processing_status"] = "EXTRACTED_AND_PROFILED_REFERENCE_ONLY"
            r["quality_status"] = "PROFILED"
    with REG_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"Wrote output_files_inventory.json ({len(inventory)} files) and reconciled registry processing statuses.")


if __name__ == "__main__":
    main()
