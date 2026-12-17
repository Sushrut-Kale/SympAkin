"""Verify official dataset sources, licenses, file lists, and sizes via live APIs and HTTP checks."""

from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests
from huggingface_hub import HfApi
from huggingface_hub.errors import GatedRepoError, RepositoryNotFoundError

from catalog_definitions import CATALOG_ENTRIES, REGISTRY_COLUMNS, SOURCE_MENTION_COLUMNS

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REGISTRY_DIR = REPO_ROOT / "01_registry"
LOGS_DIR = REPO_ROOT / "09_logs"

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SympAkin-MedicalDataRepo/1.0 (Research Data Verification)"})
HF_API = HfApi()


def check_hf(repo_id: str) -> dict:
    try:
        info = HF_API.dataset_info(repo_id=repo_id, files_metadata=True)
        card_data = getattr(info, "card_data", None)
        lic = None
        if card_data:
            lic = getattr(card_data, "license", None)
        if isinstance(lic, list):
            lic = ", ".join(str(x) for x in lic)
        siblings = getattr(info, "siblings", []) or []
        files = []
        total_bytes = 0
        for s in siblings:
            sz = getattr(s, "size", None) or 0
            total_bytes += sz
            files.append({"filename": s.rfilename, "size": sz})
        gated = bool(getattr(info, "gated", False))
        return {
            "ok": True,
            "source": "huggingface",
            "repo_id": repo_id,
            "gated": gated,
            "license": lic or "NOT_DECLARED_ON_HF_CARD",
            "last_modified": str(getattr(info, "last_modified", "") or ""),
            "file_count": len(files),
            "total_bytes": total_bytes,
            "files": files[:50],
        }
    except GatedRepoError:
        return {"ok": False, "source": "huggingface", "repo_id": repo_id, "gated": True, "error": "GATED_REPO"}
    except RepositoryNotFoundError:
        return {"ok": False, "source": "huggingface", "repo_id": repo_id, "error": "NOT_FOUND"}
    except Exception as exc:
        return {"ok": False, "source": "huggingface", "repo_id": repo_id, "error": str(exc)[:200]}


def check_figshare(article_id: str) -> dict:
    try:
        r = SESSION.get(f"https://api.figshare.com/v2/articles/{article_id}", timeout=20)
        if r.status_code != 200:
            return {"ok": False, "source": "figshare", "id": article_id, "status": r.status_code}
        data = r.json()
        lic = data.get("license", {})
        files = [
            {
                "name": f.get("name"),
                "size": f.get("size", 0),
                "download_url": f.get("download_url"),
                "md5": f.get("computed_md5"),
            }
            for f in data.get("files", [])
        ]
        return {
            "ok": True,
            "source": "figshare",
            "id": article_id,
            "title": data.get("title"),
            "doi": data.get("doi"),
            "license": lic.get("name") if isinstance(lic, dict) else str(lic),
            "license_url": lic.get("url") if isinstance(lic, dict) else "",
            "published_date": data.get("published_date"),
            "total_bytes": sum(f["size"] for f in files),
            "files": files,
        }
    except Exception as exc:
        return {"ok": False, "source": "figshare", "id": article_id, "error": str(exc)[:200]}


def check_dataverse(doi: str) -> dict:
    try:
        r = SESSION.get(
            "https://dataverse.harvard.edu/api/datasets/:persistentId",
            params={"persistentId": doi},
            timeout=25,
        )
        if r.status_code != 200:
            return {"ok": False, "source": "dataverse", "doi": doi, "status": r.status_code}
        d = r.json().get("data", {})
        latest = d.get("latestVersion", {})
        lic = latest.get("license", {})
        files = []
        for f in latest.get("files", []):
            df = f.get("dataFile", {})
            files.append(
                {
                    "id": df.get("id"),
                    "name": df.get("filename"),
                    "size": df.get("filesize", 0),
                    "md5": df.get("md5"),
                    "download_url": f"https://dataverse.harvard.edu/api/access/datafile/{df.get('id')}",
                }
            )
        return {
            "ok": True,
            "source": "dataverse",
            "doi": doi,
            "license": lic.get("name") if isinstance(lic, dict) else str(lic),
            "license_url": lic.get("uri") if isinstance(lic, dict) else "",
            "release_date": latest.get("releaseTime"),
            "version": f"{latest.get('versionNumber', '')}.{latest.get('versionMinorNumber', '')}",
            "total_bytes": sum(f["size"] for f in files),
            "files": files,
        }
    except Exception as exc:
        return {"ok": False, "source": "dataverse", "doi": doi, "error": str(exc)[:200]}


def check_github(repo: str) -> dict:
    # Use GitHub HTML / raw endpoints + API fallback so we avoid strict 60/hr unauth API rate limits
    try:
        page_url = f"https://github.com/{repo}"
        r = SESSION.head(page_url, allow_redirects=True, timeout=15)
        if r.status_code != 200:
            return {"ok": False, "source": "github", "repo": repo, "status": r.status_code}
        lic_found = "NOT_DECLARED_OR_UNCHECKED"
        for branch in ("main", "master"):
            for lic_name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
                lr = SESSION.get(
                    f"https://raw.githubusercontent.com/{repo}/{branch}/{lic_name}",
                    timeout=10,
                )
                if lr.status_code == 200 and len(lr.text) > 20:
                    head_txt = lr.text[:400].lower()
                    if "mit license" in head_txt:
                        lic_found = "MIT"
                    elif "apache license" in head_txt:
                        lic_found = "Apache-2.0"
                    elif "gnu general public license" in head_txt and "version 3" in head_txt:
                        lic_found = "GPL-3.0"
                    elif "bsd 3-clause" in head_txt or "redistribution and use in source" in head_txt:
                        lic_found = "BSD-3-Clause"
                    elif "creative commons attribution-noncommercial" in head_txt:
                        lic_found = "CC BY-NC 4.0"
                    elif "creative commons attribution 4.0" in head_txt:
                        lic_found = "CC BY 4.0"
                    elif "cc0 1.0" in head_txt:
                        lic_found = "CC0-1.0"
                    else:
                        lic_found = f"CUSTOM_LICENSE_FILE ({lic_name})"
                    break
            if lic_found != "NOT_DECLARED_OR_UNCHECKED":
                break
        return {
            "ok": True,
            "source": "github",
            "repo": repo,
            "url": r.url,
            "license": lic_found,
        }
    except Exception as exc:
        return {"ok": False, "source": "github", "repo": repo, "error": str(exc)[:200]}


def check_direct_url(url: str) -> dict:
    try:
        r = SESSION.head(url, allow_redirects=True, timeout=20)
        if r.status_code in (403, 405):
            r = SESSION.get(url, allow_redirects=True, stream=True, timeout=20)
            r.close()
        cl = r.headers.get("Content-Length")
        return {
            "ok": 200 <= r.status_code < 400,
            "url": url,
            "final_url": r.url,
            "status": r.status_code,
            "content_length": int(cl) if cl and cl.isdigit() else None,
            "content_type": r.headers.get("Content-Type", ""),
            "last_modified": r.headers.get("Last-Modified", ""),
        }
    except Exception as exc:
        return {"ok": False, "url": url, "error": str(exc)[:200]}


def check_kaggle(slug: str) -> dict:
    dl_url = f"https://www.kaggle.com/api/v1/datasets/download/{slug}"
    try:
        r = SESSION.get(
            dl_url,
            headers={"User-Agent": "Mozilla/5.0"},
            stream=True,
            allow_redirects=True,
            timeout=15,
        )
        cl = r.headers.get("Content-Length")
        ct = r.headers.get("Content-Type", "")
        st = r.status_code
        final_u = r.url
        r.close()
        return {
            "ok": st == 200 and ("zip" in ct or "octet-stream" in ct),
            "source": "kaggle",
            "slug": slug,
            "status": st,
            "content_type": ct,
            "content_length": int(cl) if cl and cl.isdigit() else None,
            "download_url": dl_url,
            "final_url": final_u,
        }
    except Exception as exc:
        return {"ok": False, "source": "kaggle", "slug": slug, "error": str(exc)[:200]}


def check_mendeley(dataset_id: str) -> dict:
    try:
        r = SESSION.get(f"https://data.mendeley.com/public-api/datasets/{dataset_id}", timeout=20)
        if r.status_code != 200:
            return {"ok": False, "source": "mendeley", "id": dataset_id, "status": r.status_code}
        d = r.json()
        files = []
        for f in d.get("files", []):
            cd = f.get("content_details", {})
            files.append(
                {
                    "name": f.get("filename"),
                    "size": cd.get("size", 0),
                    "sha256": cd.get("sha256_hash"),
                    "download_url": cd.get("download_url"),
                }
            )
        lic = d.get("data_licence", {})
        return {
            "ok": True,
            "source": "mendeley",
            "id": dataset_id,
            "doi": (d.get("doi") or {}).get("id"),
            "license": lic.get("short_name") or lic.get("name") or "NOT_REPORTED",
            "license_url": lic.get("url") or "",
            "total_bytes": sum(f["size"] for f in files),
            "files": files,
        }
    except Exception as exc:
        return {"ok": False, "source": "mendeley", "id": dataset_id, "error": str(exc)[:200]}


def check_csiro(coll_id: str) -> dict:
    try:
        r = SESSION.get(
            f"https://data.csiro.au/dap/ws/v2/collections/{coll_id}/data",
            headers={"Accept": "application/json"},
            timeout=20,
        )
        if r.status_code != 200:
            return {"ok": False, "source": "csiro", "id": coll_id, "status": r.status_code}
        d = r.json()
        files = []
        for f in d.get("file", []):
            dl = (f.get("presignedLink") or {}).get("href") or (f.get("link") or {}).get("href")
            files.append(
                {
                    "name": f.get("filename"),
                    "size": f.get("fileSize", 0),
                    "download_url": dl,
                }
            )
        return {
            "ok": True,
            "source": "csiro",
            "id": coll_id,
            "license": d.get("licence") or "CSIRO Data Licence",
            "license_url": (d.get("licenceLink") or {}).get("href", ""),
            "total_bytes": sum(f["size"] for f in files),
            "files": files,
        }
    except Exception as exc:
        return {"ok": False, "source": "csiro", "id": coll_id, "error": str(exc)[:200]}


def verify_entry(entry: dict) -> dict:
    did = entry["dataset_id"]
    res: dict = {"dataset_id": did, "checks": {}}
    if entry.get("hf_repo"):
        res["checks"]["hf"] = check_hf(entry["hf_repo"])
    if entry.get("figshare_id"):
        res["checks"]["figshare"] = check_figshare(entry["figshare_id"])
    if entry.get("dataverse_doi"):
        res["checks"]["dataverse"] = check_dataverse(entry["dataverse_doi"])
    if entry.get("mendeley_id"):
        res["checks"]["mendeley"] = check_mendeley(entry["mendeley_id"])
    if entry.get("csiro_id"):
        res["checks"]["csiro"] = check_csiro(entry["csiro_id"])
    if entry.get("gh_repo"):
        res["checks"]["github"] = check_github(entry["gh_repo"])
    if entry.get("kaggle_slug"):
        res["checks"]["kaggle"] = check_kaggle(entry["kaggle_slug"])
    if entry.get("direct_urls"):
        res["checks"]["direct_urls"] = [check_direct_url(u) for u in entry["direct_urls"]]
    if not res["checks"] and entry.get("official_dataset_url") and entry["official_dataset_url"] != "NOT_REPORTED":
        res["checks"]["landing_url"] = check_direct_url(entry["official_dataset_url"])
    return res


def classify_license_terms(lic_str: str) -> tuple[str, str, str]:
    s = lic_str.upper()
    if not s or s in ("NOT_REPORTED", "NOT_CHECKED", "UNKNOWN", "NOT_DECLARED_ON_HF_CARD", "NOT_DECLARED_OR_UNCHECKED"):
        return ("UNKNOWN", "UNKNOWN", "UNKNOWN")
    if "CC0" in s or "PUBLIC DOMAIN" in s or "MIT" in s or "BSD" in s or "APACHE" in s:
        return ("ALLOWED_WITH_ATTRIBUTION" if "MIT" in s or "BSD" in s or "APACHE" in s else "ALLOWED", "ALLOWED", "ALLOWED")
    if "CC BY-NC" in s or "NON-COMMERCIAL" in s or "NONCOMMERCIAL" in s:
        return ("PROHIBITED", "ALLOWED_WITH_ATTRIBUTION", "PROHIBITED_FOR_COMMERCIAL")
    if "CC BY-SA" in s or "ODBL" in s or "GPL" in s:
        return ("ALLOWED_SHARE_ALIKE", "ALLOWED_SHARE_ALIKE", "ALLOWED_SHARE_ALIKE")
    if "CC BY-ND" in s:
        return ("ALLOWED_NO_DERIVATIVES", "ALLOWED_NO_DERIVATIVES", "NO_DERIVATIVES")
    if "CC BY" in s:
        return ("ALLOWED_WITH_ATTRIBUTION", "ALLOWED_WITH_ATTRIBUTION", "ALLOWED_WITH_ATTRIBUTION")
    if "PHYSIONET" in s or "CREDENTIAL" in s or "AFFILIATE" in s or "SCIN" in s or "HPO" in s or "UMLS" in s:
        return ("RESTRICTED_CHECK_TERMS", "ALLOWED_UNDER_DUA", "PROHIBITED")
    return ("CHECK_SPECIFIC_TERMS", "CHECK_SPECIFIC_TERMS", "CHECK_SPECIFIC_TERMS")


def main() -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results: dict[str, dict] = {}

    with ThreadPoolExecutor(max_workers=12) as pool:
        futs = {pool.submit(verify_entry, e): e["dataset_id"] for e in CATALOG_ENTRIES}
        for fut in as_completed(futs):
            did = futs[fut]
            results[did] = fut.result()

    (LOGS_DIR / "verification_results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Update master_dataset_registry.csv and auxiliary registries
    with (REGISTRY_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    license_rows = []
    restricted_rows = []
    dup_rows = []

    for row in rows:
        did = row["dataset_id"]
        ver = results.get(did, {}).get("checks", {})
        verified_urls: list[str] = []
        expected_bytes = 0
        formats: set[str] = set()
        detected_lic = row["license"]
        status = "PENDING_VERIFICATION"
        next_act = "Verify download URL and license manually"

        hf = ver.get("hf")
        fs = ver.get("figshare")
        dv = ver.get("dataverse")
        md = ver.get("mendeley")
        cs = ver.get("csiro")
        gh = ver.get("github")
        kg = ver.get("kaggle")
        du = ver.get("direct_urls")
        lu = ver.get("landing_url")

        if fs and fs.get("ok"):
            verified_urls.append(f"https://figshare.com/articles/dataset/{fs['id']}")
            expected_bytes = max(expected_bytes, fs.get("total_bytes") or 0)
            if fs.get("license"):
                detected_lic = fs["license"]
            if fs.get("license_url"):
                row["license_url"] = fs["license_url"]
            if fs.get("doi") and row["DOI"] == "NOT_REPORTED":
                row["DOI"] = fs["doi"]
            for fl in fs.get("files", []):
                if "." in (fl.get("name") or ""):
                    formats.add(fl["name"].split(".")[-1].lower())
            status = "VERIFIED_READY"
            next_act = "Download from Figshare API"

        if dv and dv.get("ok"):
            verified_urls.append(f"https://dataverse.harvard.edu/dataset.xhtml?persistentId={dv['doi']}")
            expected_bytes = max(expected_bytes, dv.get("total_bytes") or 0)
            if dv.get("license"):
                detected_lic = dv["license"]
            if dv.get("license_url"):
                row["license_url"] = dv["license_url"]
            if dv.get("version"):
                row["dataset_version"] = dv["version"]
            for fl in dv.get("files", []):
                if "." in (fl.get("name") or ""):
                    formats.add(fl["name"].split(".")[-1].lower())
            status = "VERIFIED_READY"
            next_act = "Download from Harvard Dataverse API"

        if hf and hf.get("ok"):
            verified_urls.append(f"https://huggingface.co/datasets/{hf['repo_id']}")
            if hf.get("total_bytes"):
                expected_bytes = max(expected_bytes, hf["total_bytes"])
            if hf.get("license") and hf["license"] != "NOT_DECLARED_ON_HF_CARD" and detected_lic in ("NOT_REPORTED", "NOT_CHECKED"):
                detected_lic = hf["license"]
            if hf.get("last_modified"):
                row["latest_release_date"] = hf["last_modified"][:10]
            for fl in hf.get("files", []):
                if "." in fl["filename"]:
                    formats.add(fl["filename"].split(".")[-1].lower())
            if hf.get("gated"):
                status = "AUTHENTICATION_REQUIRED"
                next_act = "Accept HuggingFace gated dataset terms and configure HF_TOKEN"
            else:
                status = "VERIFIED_READY"
                next_act = "Download via huggingface_hub"
        elif hf and hf.get("gated"):
            status = "AUTHENTICATION_REQUIRED"
            next_act = "Accept HuggingFace gated dataset terms and configure HF_TOKEN"

        if du:
            ok_urls = [u for u in du if u.get("ok")]
            if ok_urls:
                for u in ok_urls:
                    verified_urls.append(u["final_url"])
                    if u.get("content_length"):
                        expected_bytes += u["content_length"]
                    ext = u["url"].split("?")[0].split(".")[-1].lower()
                    if len(ext) <= 5:
                        formats.add(ext)
                status = "VERIFIED_READY"
                next_act = "Download direct URLs"

        if gh and gh.get("ok"):
            verified_urls.append(gh["url"])
            if detected_lic in ("NOT_REPORTED", "NOT_CHECKED") and gh.get("license") not in ("NOT_DECLARED_OR_UNCHECKED", None):
                detected_lic = gh["license"]
            if status == "PENDING_VERIFICATION":
                if row["access_type"] == "CREDENTIALED":
                    status = "CREDENTIALING_REQUIRED"
                    next_act = f"Requires credentials: {row['credential_requirements']}"
                else:
                    status = "VERIFIED_READY"
                    next_act = "Clone/download GitHub repository and inspect data files"

        if kg:
            if kg.get("ok"):
                verified_urls.append(kg["download_url"])
                if kg.get("content_length"):
                    expected_bytes = max(expected_bytes, kg["content_length"])
                formats.add("zip")
                if status == "PENDING_VERIFICATION":
                    status = "VERIFIED_READY"
                    next_act = "Download public Kaggle dataset archive"
            elif status == "PENDING_VERIFICATION":
                status = "AUTHENTICATION_REQUIRED"
                row["credential_requirements"] = "Kaggle API credentials"
                next_act = "Configure Kaggle API credentials"

        if md and md.get("ok"):
            verified_urls.append(f"https://data.mendeley.com/datasets/{md['id']}")
            expected_bytes = max(expected_bytes, md.get("total_bytes") or 0)
            if md.get("license"):
                detected_lic = md["license"]
            if md.get("license_url"):
                row["license_url"] = md["license_url"]
            if md.get("doi"):
                row["DOI"] = md["doi"]
            for fl in md.get("files", []):
                if "." in (fl.get("name") or ""):
                    formats.add(fl["name"].split(".")[-1].lower())
            status = "VERIFIED_READY"
            next_act = "Download from Mendeley public API"

        if cs and cs.get("ok"):
            verified_urls.append(f"https://data.csiro.au/collection/csiro:{cs['id']}")
            expected_bytes = max(expected_bytes, cs.get("total_bytes") or 0)
            if cs.get("license"):
                detected_lic = cs["license"]
            if cs.get("license_url"):
                row["license_url"] = cs["license_url"]
            formats.add("zip")
            status = "VERIFIED_READY"
            next_act = "Download from CSIRO DAP API"

        # Handle credentialed / license-gated datasets explicitly
        if row["access_type"] == "CREDENTIALED" and status in ("PENDING_VERIFICATION", "VERIFIED_READY"):
            status = "CREDENTIALING_REQUIRED"
            next_act = f"Requires authorized credentials: {row['credential_requirements']}"
        elif row["access_type"] in ("LICENSE_REQUIRED", "REGISTRATION_REQUIRED") and status == "PENDING_VERIFICATION":
            status = "LICENSE_ACCEPTANCE_REQUIRED" if row["access_type"] == "LICENSE_REQUIRED" else "AUTHENTICATION_REQUIRED"
            next_act = f"Requires registration/license: {row['credential_requirements']}"

        if lu and status == "PENDING_VERIFICATION":
            if lu.get("ok"):
                verified_urls.append(lu.get("final_url", ""))
                status = "MANUAL_ACTION_REQUIRED"
                next_act = "Inspect official portal for bulk export or programmatic endpoint"
            else:
                status = "SOURCE_UNAVAILABLE"
                next_act = f"Verify official source URL (HTTP check returned {lu.get('status') or lu.get('error')})"

        if verified_urls:
            row["verified_download_url"] = " | ".join(dict.fromkeys(verified_urls))
        if expected_bytes > 0:
            row["expected_size_bytes"] = str(expected_bytes)
        if formats:
            row["file_formats"] = ", ".join(sorted(formats))

        row["license"] = detected_lic
        comm, res_use, redist = classify_license_terms(detected_lic)
        row["commercial_use_status"] = comm
        row["research_use_status"] = res_use
        row["redistribution_status"] = redist
        row["download_status"] = status
        row["verified_at"] = now
        row["next_required_action"] = next_act

        license_rows.append(
            {
                "dataset_id": did,
                "canonical_dataset_name": row["canonical_dataset_name"],
                "license": row["license"],
                "license_url": row["license_url"],
                "commercial_use_status": comm,
                "research_use_status": res_use,
                "redistribution_status": redist,
                "access_type": row["access_type"],
            }
        )

        if status in ("CREDENTIALING_REQUIRED", "AUTHENTICATION_REQUIRED", "LICENSE_ACCEPTANCE_REQUIRED", "AUTHOR_PERMISSION_REQUIRED", "PAID_ACCESS_REQUIRED", "MANUAL_ACTION_REQUIRED", "SOURCE_UNAVAILABLE"):
            restricted_rows.append(
                {
                    "dataset_id": did,
                    "canonical_dataset_name": row["canonical_dataset_name"],
                    "official_dataset_url": row["official_dataset_url"],
                    "download_status": status,
                    "access_type": row["access_type"],
                    "credential_requirements": row["credential_requirements"],
                    "license": row["license"],
                    "next_required_action": next_act,
                }
            )

        if row["duplicate_group_id"] != "NULL" or row["parent_dataset_id"] != "NULL":
            dup_rows.append(
                {
                    "dataset_id": did,
                    "canonical_dataset_name": row["canonical_dataset_name"],
                    "parent_dataset_id": row["parent_dataset_id"],
                    "duplicate_group_id": row["duplicate_group_id"],
                    "relationship_note": row["limitations"],
                }
            )

    with (REGISTRY_DIR / "master_dataset_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REGISTRY_COLUMNS)
        w.writeheader()
        w.writerows(rows)

    with (REGISTRY_DIR / "license_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["dataset_id", "canonical_dataset_name", "license", "license_url", "commercial_use_status", "research_use_status", "redistribution_status", "access_type"],
        )
        w.writeheader()
        w.writerows(license_rows)

    with (REGISTRY_DIR / "restricted_access_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["dataset_id", "canonical_dataset_name", "official_dataset_url", "download_status", "access_type", "credential_requirements", "license", "next_required_action"],
        )
        w.writeheader()
        w.writerows(restricted_rows)

    with (REGISTRY_DIR / "duplicate_registry.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["dataset_id", "canonical_dataset_name", "parent_dataset_id", "duplicate_group_id", "relationship_note"],
        )
        w.writeheader()
        w.writerows(dup_rows)

    # Also update source_mentions.csv verification_status
    status_by_id = {r["dataset_id"]: r["download_status"] for r in rows}
    with (REGISTRY_DIR / "source_mentions.csv").open("r", encoding="utf-8") as f:
        m_rows = list(csv.DictReader(f))
    for mr in m_rows:
        st = status_by_id.get(mr["canonical_dataset_id"], "PENDING_VERIFICATION")
        mr["verification_status"] = "VERIFIED" if st not in ("PENDING_VERIFICATION", "SOURCE_UNAVAILABLE") else st
    with (REGISTRY_DIR / "source_mentions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SOURCE_MENTION_COLUMNS)
        w.writeheader()
        w.writerows(m_rows)

    from collections import Counter
    counts = Counter(r["download_status"] for r in rows)
    total_exp = sum(int(r["expected_size_bytes"]) for r in rows if r["expected_size_bytes"].isdigit())
    print("Verification summary:", dict(counts))
    print(f"Known expected bytes across verified APIs: {total_exp / (1024**3):.2f} GiB")


if __name__ == "__main__":
    main()
