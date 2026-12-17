"""Generate initial source_mentions.csv, master_dataset_registry.csv, and auxiliary registries."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from catalog_definitions import (
    CATALOG_ENTRIES,
    REGISTRY_COLUMNS,
    SOURCE_MENTION_COLUMNS,
)

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REGISTRY_DIR = REPO_ROOT / "01_registry"


def build_source_mentions() -> list[dict[str, str]]:
    mentions: list[dict[str, str]] = []
    idx = 1

    for entry in CATALOG_ENTRIES:
        did = str(entry["dataset_id"])
        name = str(entry["canonical_dataset_name"])
        url = str(entry["official_dataset_url"])

        if entry["pdf_ref"]:
            mentions.append(
                {
                    "mention_id": f"M-{idx:04d}",
                    "source_document": "Medical datasets for adaptive symptom assessment.pdf",
                    "page_or_line_reference": str(entry["pdf_ref"]),
                    "original_dataset_name": name,
                    "original_url": url,
                    "original_reported_statistics": str(entry["pdf_stats"]),
                    "original_reported_license": str(entry["pdf_lic"]),
                    "canonical_dataset_id": did,
                    "verification_status": "PENDING_VERIFICATION",
                }
            )
            idx += 1

        if entry["checklist_cat"]:
            mentions.append(
                {
                    "mention_id": f"M-{idx:04d}",
                    "source_document": "Master Instruction Section 4 Mandatory Checklist",
                    "page_or_line_reference": str(entry["checklist_cat"]),
                    "original_dataset_name": name,
                    "original_url": url,
                    "original_reported_statistics": "NOT_REPORTED",
                    "original_reported_license": "NOT_REPORTED",
                    "canonical_dataset_id": did,
                    "verification_status": "PENDING_VERIFICATION",
                }
            )
            idx += 1

    return mentions


def build_master_registry() -> list[dict[str, str]]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows: list[dict[str, str]] = []

    for e in CATALOG_ENTRIES:
        row = {col: "NOT_REPORTED" for col in REGISTRY_COLUMNS}
        for k in [
            "dataset_id",
            "canonical_dataset_name",
            "alternative_names",
            "category",
            "creator",
            "institution",
            "official_repository",
            "official_dataset_url",
            "verified_download_url",
            "associated_paper",
            "DOI",
            "publication_year",
            "access_type",
            "credential_requirements",
            "data_origin",
            "medical_validation_status",
            "languages",
            "geographic_coverage",
            "parent_dataset_id",
            "duplicate_group_id",
            "contains_negative_evidence",
            "contains_uncertain_evidence",
            "contains_differential_diagnosis",
            "contains_confirmed_diagnosis",
            "contains_symptom_probabilities",
            "contains_triage_information",
            "contains_demographics",
            "contains_medical_history",
        ]:
            row[k] = str(e[k])

        row["latest_release_date"] = "NOT_REPORTED"
        row["dataset_version"] = "NOT_REPORTED"
        row["license"] = str(e["pdf_lic"]) if e["pdf_lic"] != "NOT_REPORTED" else "NOT_REPORTED"
        row["license_url"] = "NOT_REPORTED"
        row["commercial_use_status"] = "UNKNOWN"
        row["research_use_status"] = "UNKNOWN"
        row["redistribution_status"] = "UNKNOWN"
        row["number_of_diseases"] = "NULL"
        row["number_of_symptoms"] = "NULL"
        row["number_of_patients"] = "NULL"
        row["number_of_encounters"] = "NULL"
        row["number_of_questions"] = "NULL"
        row["number_of_conversations"] = "NULL"
        row["number_of_records"] = "NULL"
        row["file_formats"] = "NOT_REPORTED"
        row["expected_size_bytes"] = "NULL"
        row["downloaded_size_bytes"] = "0"
        row["derivative_dataset_ids"] = "NULL"
        row["download_status"] = "PENDING_VERIFICATION"
        row["processing_status"] = "NOT_STARTED"
        row["quality_status"] = "NOT_ASSESSED"
        row["local_path"] = "NULL"
        row["SHA256"] = "NULL"
        row["verified_at"] = now
        row["limitations"] = str(e.get("notes") or "NOT_REPORTED")
        row["next_required_action"] = "Run automated source and license verification"
        rows.append(row)

    return rows


def main() -> None:
    mentions = build_source_mentions()
    with (REGISTRY_DIR / "source_mentions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SOURCE_MENTION_COLUMNS)
        w.writeheader()
        w.writerows(mentions)

    master_rows = build_master_registry()
    with (REGISTRY_DIR / "master_dataset_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REGISTRY_COLUMNS)
        w.writeheader()
        w.writerows(master_rows)

    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_canonical_datasets": len(master_rows),
        "total_source_mentions": len(mentions),
        "entries": [
            {
                "dataset_id": e["dataset_id"],
                "raw_subdir": e["raw_subdir"],
                "hf_repo": e["hf_repo"],
                "gh_repo": e["gh_repo"],
                "kaggle_slug": e["kaggle_slug"],
                "figshare_id": e["figshare_id"],
                "zenodo_id": e["zenodo_id"],
                "dataverse_doi": e["dataverse_doi"],
                "mendeley_id": e.get("mendeley_id"),
                "csiro_id": e.get("csiro_id"),
                "direct_urls": e["direct_urls"],
                "access_type": e["access_type"],
            }
            for e in CATALOG_ENTRIES
        ],
    }
    (REGISTRY_DIR / "download_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote {len(mentions)} source mentions and {len(master_rows)} master registry entries.")


if __name__ == "__main__":
    main()
