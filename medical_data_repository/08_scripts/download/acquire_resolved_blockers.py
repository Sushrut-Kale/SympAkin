"""Acquire newly resolved Task 3 public datasets (MedlinePlus Genetics, CHV, ICD-10, NAMCS, NHANES, SPOKE metadata) and probe PMC4572507/PRO-CTCAE/NHAMCS layout."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_DIR = REPO_ROOT / "02_raw"
REG_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"
STATE_PATH = REPO_ROOT / "09_logs" / "download_state.json"

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (SympAkin-Research/1.0)"})


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.stat().st_size == 0:
        with S.get(url, stream=True, timeout=60, allow_redirects=True) as r:
            r.raise_for_status()
            with dest.open("wb") as f:
                for ch in r.iter_content(1024 * 1024):
                    if ch:
                        f.write(ch)
    return {"path": str(dest), "size_bytes": dest.stat().st_size, "sha256": sha256_file(dest)}


def clone_repo(gh_repo: str, dest_dir: Path) -> list[dict]:
    repo_dir = dest_dir / "github_repo"
    if not (repo_dir / ".git").exists():
        subprocess.run(["git", "clone", "--depth", "1", f"https://github.com/{gh_repo}.git", str(repo_dir)], check=True, timeout=180)
    return [{"path": str(p), "size_bytes": p.stat().st_size} for p in sorted(repo_dir.rglob("*")) if p.is_file() and ".git" not in p.parts]


def update_registry(did: str, subdir: str, files: list[dict], dl_url: str, lic: str, comm: str, res_u: str, red: str) -> None:
    dest_dir = RAW_DIR / subdir / did
    mf = dest_dir / "_acquisition_manifest.json"
    tot = sum(f["size_bytes"] for f in files)
    mf.write_text(json.dumps({"dataset_id": did, "acquired_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "file_count": len(files), "total_bytes": tot, "files": files, "errors": []}, indent=2), encoding="utf-8")
    msha = sha256_file(mf)

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    state[did] = {"dataset_id": did, "local_path": str(dest_dir), "total_bytes": tot, "file_count": len(files), "manifest_sha256": msha, "errors": []}
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")

    with REG_PATH.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["dataset_id"] == did:
            r["verified_download_url"] = dl_url
            r["license"] = lic
            r["commercial_use_status"] = comm
            r["research_use_status"] = res_u
            r["redistribution_status"] = red
            r["download_status"] = "DOWNLOADED_AND_VERIFIED"
            r["downloaded_size_bytes"] = str(tot)
            r["local_path"] = str(dest_dir)
            r["SHA256"] = msha
            r["next_required_action"] = "Proceed to extraction and standardization"
    with REG_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    # 1. MedlinePlus Genetics XML
    print("Acquiring medlineplus_genetics ...", flush=True)
    f1 = download_file("https://medlineplus.gov/download/ghr-summaries.xml", RAW_DIR / "ontologies/medlineplus_genetics/direct/ghr-summaries.xml")
    update_registry("medlineplus_genetics", "ontologies", [f1], "https://medlineplus.gov/download/ghr-summaries.xml", "Public Domain (US NLM)", "ALLOWED", "ALLOWED", "ALLOWED")
    print("  medlineplus_genetics:", f1["size_bytes"], "bytes")

    # 2. CHV via Planeshifter/node-chvocab
    print("Acquiring chv ...", flush=True)
    chv_files = clone_repo("Planeshifter/node-chvocab", RAW_DIR / "ontologies/chv")
    update_registry("chv", "ontologies", chv_files, "https://github.com/Planeshifter/node-chvocab", "OAC CHV / MIT code (check NLM CHV terms)", "CHECK_SPECIFIC_TERMS", "ALLOWED", "ALLOWED")
    print("  chv:", len(chv_files), "files")

    # 3. ICD-10 CSV mirror k4m1113/ICD-10-CSV
    print("Acquiring icd10 ...", flush=True)
    icd_files = clone_repo("k4m1113/ICD-10-CSV", RAW_DIR / "ontologies/icd10")
    update_registry("icd10", "ontologies", icd_files, "https://github.com/k4m1113/ICD-10-CSV", "WHO ICD-10 (derived CSV mirror; WHO terms apply)", "CHECK_SPECIFIC_TERMS", "ALLOWED", "CHECK_SPECIFIC_TERMS")
    print("  icd10:", len(icd_files), "files")

    # 4. NAMCS latest ZIP from CDC FTP
    print("Acquiring namcs ...", flush=True)
    r_namcs = S.get("https://ftp.cdc.gov/pub/health_statistics/nchs/datasets/NAMCS/", timeout=20)
    zips = re.findall(r'href=["\']([^"\']+\.zip)["\']', r_namcs.text, re.I)
    # Pick latest standard namcsYYYY.zip (not chc)
    std_zips = [z for z in zips if re.search(r"namcs\d{4}\.zip$", z, re.I)]
    latest_namcs = std_zips[-1] if std_zips else zips[-1]
    if not latest_namcs.startswith("http"):
        latest_namcs = "https://ftp.cdc.gov" + latest_namcs
    f_namcs = download_file(latest_namcs, RAW_DIR / "epidemiology/namcs/direct" / Path(latest_namcs).name)
    update_registry("namcs", "epidemiology", [f_namcs], latest_namcs, "US CDC Public-Use Data", "ALLOWED", "ALLOWED", "ALLOWED")
    print("  namcs:", latest_namcs, f_namcs["size_bytes"], "bytes")

    # 5. NHANES 2021-2023 Demographics + Medical Conditions XPT
    print("Acquiring nhanes ...", flush=True)
    nh_files = []
    for fn in ["DEMO_L.XPT", "MCQ_L.XPT"]:
        u = f"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/{fn}"
        nh_files.append(download_file(u, RAW_DIR / "epidemiology/nhanes/direct" / fn))
    update_registry("nhanes", "epidemiology", nh_files, "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/", "US CDC Public-Use Data", "ALLOWED", "ALLOWED", "ALLOWED")
    print("  nhanes:", sum(x["size_bytes"] for x in nh_files), "bytes")

    # 6. SPOKE Swagger & API types metadata (note bulk Neo4j dump still requires UCSF contact)
    print("Probing SPOKE API ...", flush=True)
    sp_dir = RAW_DIR / "knowledge_graphs/spoke/direct"
    f_sp1 = download_file("https://spoke.rbvi.ucsf.edu/swagger_v1.json", sp_dir / "swagger_v1.json")
    try:
        f_sp2 = download_file("https://spoke.rbvi.ucsf.edu/api/v1/types", sp_dir / "types.json")
        print("  SPOKE API types:", f_sp2["size_bytes"], "bytes")
    except Exception as e:
        print("  SPOKE types note:", e)

    # 7. Probe NHAMCS documentation / SAS layout on CDC FTP
    r_nhamcs_doc = S.get("https://ftp.cdc.gov/pub/health_statistics/nchs/dataset_documentation/nhamcs/", timeout=20)
    print("NHAMCS_DOC_FILES:", re.findall(r'href=["\']([^"\']*(?:ed2021|ed21)[^"\']*)["\']', r_nhamcs_doc.text, re.I)[:10])
    r_nhamcs_sas = S.get("https://ftp.cdc.gov/pub/health_statistics/nchs/program_code/NHAMCS/", timeout=20)
    print("NHAMCS_SAS_FILES:", re.findall(r'href=["\']([^"\']*(?:2021|21)[^"\']*)["\']', r_nhamcs_sas.text, re.I)[:10])

    # 8. Probe PRO-CTCAE downloadable files & PMC4572507 supplementary files
    r_pro = S.get("https://healthcaredelivery.cancer.gov/pro-ctcae/instrument-pro.html", timeout=20)
    print("PRO_CTCAE_LINKS:", re.findall(r'href=["\']([^"\']*\.(?:pdf|xlsx|xls|csv|zip))["\']', r_pro.text, re.I)[:10])
    r_pmc = S.get("https://pmc.ncbi.nlm.nih.gov/articles/PMC4572507/", timeout=20)
    print("PMC4572507_SUPP:", re.findall(r'href=["\']([^"\']*(?:bin|supp|gz|zip|tsv|csv|txt)[^"\']*)["\']', r_pmc.text, re.I)[:10])


if __name__ == "__main__":
    main()
