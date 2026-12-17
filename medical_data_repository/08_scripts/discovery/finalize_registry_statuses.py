"""Reconcile final non-downloaded statuses and refresh restricted_access_registry.csv."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REGISTRY_DIR = REPO_ROOT / "01_registry"


def main() -> None:
    reg_path = REGISTRY_DIR / "master_dataset_registry.csv"
    with reg_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    reclassify = {
        "primekg_plus": (
            "NOT_A_DOWNLOADABLE_DATASET",
            "Preprint paper (bioRxiv 2026) without standalone verified data release archive.",
            "Monitor bioRxiv / Harvard Dataverse for official PrimeKG-Plus data release.",
        ),
        "mtdiag": (
            "METADATA_ONLY",
            "Published research benchmark aggregating DDXPlus/MIMIC-IV/AJCR; no standalone public bulk download URL found.",
            "Check author publication supplementary links or reconstruct from DDXPlus + MIMIC-IV.",
        ),
        "llm_emergency_triage_bench": (
            "METADATA_ONLY",
            "Benchmark framework paper without standalone public data download endpoint.",
            "Check author repository release when published.",
        ),
        "open_access_medical_kb": (
            "METADATA_ONLY",
            "BMC Medical Informatics paper reference without verified standalone downloadable data archive.",
            "Locate supplementary archive or construct from ICD-10/SNOMED CT mappings.",
        ),
        "indicmeddialog": (
            "SOURCE_UNAVAILABLE",
            "2026 preprint extending MDDial; listed GitHub/HF dataset repository not publicly accessible (404).",
            "Monitor paper repository or contact authors for dataset release.",
        ),
        "medaiddialog": (
            "SOURCE_UNAVAILABLE",
            "2026 preprint extending MDDial; listed HuggingFace dataset repository not publicly accessible (404).",
            "Monitor paper repository or contact authors for dataset release.",
        ),
        "hpo_text_mined_common": (
            "MANUAL_ACTION_REQUIRED",
            "Groza et al. 2015 text-mined PubMed co-mentions; standalone archive URL not hosted on current HPO PURL.",
            "Retrieve supplementary data from PMC4572507 or HPO legacy archive.",
        ),
        "symcat_synthetic": (
            "NOT_A_DOWNLOADABLE_DATASET",
            "SympCheck/NeuralSymptomChecker GitHub repo contains Kedro pipeline code only (.gitkeep in data/01_raw).",
            "Run data-generation pipeline against acquired SymCAT CSVs (`symcat`) if synthetic training records are desired.",
        ),
        "ddx_es": (
            "DUPLICATE_ALIAS",
            "DDXPlus English/Spanish release variants are covered under canonical DDXPlus (`ddxplus`).",
            "Inspect DDXPlus release archive for language coverage.",
        ),
    }

    restricted_rows = []
    for r in rows:
        did = r["dataset_id"]
        if did in reclassify and r["download_status"] not in ("DOWNLOADED_AND_VERIFIED",):
            st, lim, nxt = reclassify[did]
            r["download_status"] = st
            r["limitations"] = lim
            r["next_required_action"] = nxt
        elif did == "symcat_synthetic":
            st, lim, nxt = reclassify[did]
            r["download_status"] = st
            r["limitations"] = lim
            r["next_required_action"] = nxt

        if r["download_status"] not in ("DOWNLOADED_AND_VERIFIED", "DUPLICATE_ALIAS"):
            restricted_rows.append(
                {
                    "dataset_id": did,
                    "canonical_dataset_name": r["canonical_dataset_name"],
                    "official_dataset_url": r["official_dataset_url"],
                    "download_status": r["download_status"],
                    "access_type": r["access_type"],
                    "credential_requirements": r["credential_requirements"],
                    "license": r["license"],
                    "next_required_action": r["next_required_action"],
                }
            )

    with reg_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    with (REGISTRY_DIR / "restricted_access_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["dataset_id", "canonical_dataset_name", "official_dataset_url", "download_status", "access_type", "credential_requirements", "license", "next_required_action"],
        )
        w.writeheader()
        w.writerows(restricted_rows)

    print("RECONCILED_STATUSES:", dict(Counter(r["download_status"] for r in rows)))
    print("RESTRICTED_OR_UNACQUIRED_COUNT:", len(restricted_rows))


if __name__ == "__main__":
    main()
