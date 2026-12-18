"""Sync V2 registry after Task 3 blocker acquisitions, refresh profiles, and check status consistency."""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REGISTRY_DIR = REPO_ROOT / "01_registry"
PROFILES_DIR = REPO_ROOT / "06_quality_reports" / "dataset_profiles"
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "extraction"))
from extract_and_profile import profile_dataset  # noqa: E402


def main() -> None:
    reg_path = REGISTRY_DIR / "master_dataset_registry.csv"
    with reg_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # Refresh metadata/statuses for Task 3 partial or newly clarified blockers
    v2_updates = {
        "spoke": {
            "download_status": "PARTIALLY_DOWNLOADED",
            "local_path": str(REPO_ROOT / "02_raw" / "knowledge_graphs" / "spoke"),
            "downloaded_size_bytes": "12808",
            "verified_download_url": "https://spoke.rbvi.ucsf.edu/api/v1/types",
            "limitations": "Public REST API live metadata (swagger_v1.json, types.json) acquired; full bulk Neo4j dump requires UCSF collaboration/permission.",
            "next_required_action": "Contact UCSF Baranzini Lab / SPOKE team for bulk Neo4j dump or query specific nodes via https://spoke.rbvi.ucsf.edu/api/v1/.",
        },
        "nhamcs": {
            "download_status": "DOWNLOADED_AND_VERIFIED",
            "limitations": "Public CDC 2021 ED fixed-width microdata (2,382 bytes/row) + official PDF codebook doc21-ed-508.Pdf acquired.",
            "next_required_action": "None (acquired and documented).",
        },
        "namcs": {
            "access_type": "PUBLIC_OPEN",
            "credential_requirements": "NONE",
            "commercial_use_status": "ALLOWED_PUBLIC_DOMAIN",
            "research_use_status": "ALLOWED",
            "redistribution_status": "ALLOWED",
        },
        "nhanes": {
            "access_type": "PUBLIC_OPEN",
            "credential_requirements": "NONE",
            "commercial_use_status": "ALLOWED_PUBLIC_DOMAIN",
            "research_use_status": "ALLOWED",
            "redistribution_status": "ALLOWED",
        },
        "medlineplus_genetics": {
            "access_type": "PUBLIC_OPEN",
            "credential_requirements": "NONE",
            "commercial_use_status": "ALLOWED_PUBLIC_DOMAIN",
            "research_use_status": "ALLOWED",
            "redistribution_status": "ALLOWED",
        },
        "pro_ctcae": {
            "access_type": "PUBLIC_OPEN",
            "credential_requirements": "NONE",
            "commercial_use_status": "ALLOWED_PUBLIC_DOMAIN",
            "research_use_status": "ALLOWED",
            "redistribution_status": "ALLOWED",
        },
        "chv": {
            "access_type": "PUBLIC_OPEN",
            "credential_requirements": "NONE",
            "research_use_status": "ALLOWED",
        },
        "icd10": {
            "access_type": "PUBLIC_OPEN",
            "credential_requirements": "NONE",
            "research_use_status": "ALLOWED",
        },
        "diseasematcher": {
            "access_type": "REGISTRATION_REQUIRED",
            "credential_requirements": "HF_TOKEN_OR_GATED_ACCESS",
        },
        "eka_care_clinical_notes": {
            "access_type": "REGISTRATION_REQUIRED",
            "credential_requirements": "HF_TOKEN_OR_GATED_ACCESS",
        },
    }

    summary_path = PROFILES_DIR / "_all_profiles_summary.json"
    profiles_summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}

    target_reprofile = {"mesh", "medlineplus_genetics", "chv", "icd10", "namcs", "nhanes", "pro_ctcae", "spoke", "nhamcs"}

    restricted_rows = []
    license_rows = []

    for r in rows:
        did = r["dataset_id"]
        if did in v2_updates:
            for k, v in v2_updates[did].items():
                r[k] = v

        # Ensure consistency between download_status and access_type for newly downloaded public datasets
        if r["download_status"] == "DOWNLOADED_AND_VERIFIED" and r["access_type"] == "RESTRICTED":
            # Datasets downloaded cleanly via public endpoints shouldn't say restricted access unless partial/demo
            if did not in ("mimic_iv_ed_demo",):
                r["access_type"] = "PUBLIC_OPEN"

        if did in target_reprofile and r["download_status"] in ("DOWNLOADED_AND_VERIFIED", "PARTIALLY_DOWNLOADED"):
            ext_dir = REPO_ROOT / "03_extracted" / did
            raw_dir = Path(r["local_path"])
            prof_dir = ext_dir if ext_dir.exists() else raw_dir
            prof = profile_dataset(r, prof_dir)
            profiles_summary[did] = {
                "files": prof["total_extracted_files"],
                "bytes": prof["total_extracted_bytes"],
                "rows": prof["observed_total_rows_in_profiled_files"],
            }
            if prof["observed_total_rows_in_profiled_files"] > 0 and r["number_of_records"] in ("NULL", "NOT_REPORTED", ""):
                r["number_of_records"] = str(prof["observed_total_rows_in_profiled_files"])
            r["processing_status"] = "EXTRACTED_AND_PROFILED"
            r["quality_status"] = "PROFILED"

        if r["download_status"] not in ("DOWNLOADED_AND_VERIFIED", "DUPLICATE_ALIAS"):
            restricted_rows.append({
                "dataset_id": did,
                "canonical_dataset_name": r["canonical_dataset_name"],
                "official_dataset_url": r["official_dataset_url"],
                "download_status": r["download_status"],
                "access_type": r["access_type"],
                "credential_requirements": r["credential_requirements"],
                "license": r["license"],
                "next_required_action": r["next_required_action"],
            })

        license_rows.append({
            "dataset_id": did,
            "canonical_dataset_name": r["canonical_dataset_name"],
            "license": r["license"],
            "license_url": r["license_url"],
            "commercial_use_status": r["commercial_use_status"],
            "research_use_status": r["research_use_status"],
            "redistribution_status": r["redistribution_status"],
            "access_type": r["access_type"],
        })

    with reg_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    with (REGISTRY_DIR / "restricted_access_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "dataset_id",
                "canonical_dataset_name",
                "official_dataset_url",
                "download_status",
                "access_type",
                "credential_requirements",
                "license",
                "next_required_action",
            ],
        )
        w.writeheader()
        w.writerows(restricted_rows)

    with (REGISTRY_DIR / "license_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "dataset_id",
                "canonical_dataset_name",
                "license",
                "license_url",
                "commercial_use_status",
                "research_use_status",
                "redistribution_status",
                "access_type",
            ],
        )
        w.writeheader()
        w.writerows(license_rows)

    summary_path.write_text(json.dumps(profiles_summary, indent=2), encoding="utf-8")

    st_counts = dict(Counter(r["download_status"] for r in rows))
    pair_counts = dict(Counter((r["download_status"], r["access_type"]) for r in rows))
    print("REGISTRY_STATUS_COUNTS:", json.dumps(st_counts, indent=2))
    print("STATUS_ACCESS_PAIRS:", json.dumps({str(k): v for k, v in pair_counts.items()}, indent=2))
    print("PROFILES_TOTAL:", len(profiles_summary), "RESTRICTED_ROWS:", len(restricted_rows))


if __name__ == "__main__":
    main()
