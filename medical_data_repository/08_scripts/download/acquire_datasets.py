"""Resumable, integrity-verified multi-source dataset downloader for medical_data_repository."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import requests
from huggingface_hub import snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "discovery"))
from catalog_definitions import CATALOG_ENTRIES, REGISTRY_COLUMNS  # noqa: E402

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REGISTRY_DIR = REPO_ROOT / "01_registry"
RAW_DIR = REPO_ROOT / "02_raw"
LOGS_DIR = REPO_ROOT / "09_logs"
STATE_FILE = LOGS_DIR / "download_state.json"

MIN_FREE_BYTES = 10 * 1024 * 1024 * 1024  # Keep at least 10 GiB headroom on S:\

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (SympAkin-Research-Downloader/1.0)"})


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_disk_space(required_bytes: int = 0) -> None:
    usage = shutil.disk_usage(REPO_ROOT)
    if usage.free < MIN_FREE_BYTES + required_bytes:
        raise RuntimeError(
            f"Insufficient storage on {REPO_ROOT}: free={usage.free}, required={required_bytes + MIN_FREE_BYTES}"
        )


def download_url_resumable(
    url: str,
    dest_path: Path,
    expected_md5: str | None = None,
    expected_sha256: str | None = None,
    retries: int = 4,
) -> dict[str, Any]:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest_path.with_name(dest_path.name + ".part")

    # Existing verified file detection
    if dest_path.exists() and dest_path.stat().st_size > 0:
        if expected_sha256 and sha256_file(dest_path).lower() != expected_sha256.lower():
            dest_path.unlink()
        elif expected_md5 and md5_file(dest_path).lower() != expected_md5.lower():
            dest_path.unlink()
        else:
            return {
                "path": str(dest_path),
                "size_bytes": dest_path.stat().st_size,
                "sha256": sha256_file(dest_path),
                "cached": True,
            }

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            existing = part_path.stat().st_size if part_path.exists() else 0
            headers = {}
            if existing > 0:
                headers["Range"] = f"bytes={existing}-"

            with SESSION.get(url, headers=headers, stream=True, allow_redirects=True, timeout=60) as r:
                if r.status_code == 416 and existing > 0:
                    part_path.replace(dest_path)
                    break
                r.raise_for_status()

                if existing > 0 and r.status_code == 200:
                    # Server ignored Range; restart cleanly
                    existing = 0
                    mode = "wb"
                elif r.status_code == 206:
                    mode = "ab"
                else:
                    mode = "wb"

                cl = r.headers.get("Content-Length")
                if cl and cl.isdigit():
                    check_disk_space(int(cl))

                with part_path.open(mode) as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)

                # Verify content length if full transfer
                if cl and cl.isdigit() and mode == "wb":
                    actual = part_path.stat().st_size
                    if actual != int(cl):
                        raise IOError(f"Size mismatch for {url}: got {actual}, expected {cl}")

            part_path.replace(dest_path)
            break
        except Exception as exc:
            last_err = exc
            time.sleep(2 ** attempt)
    else:
        raise RuntimeError(f"Failed downloading {url}: {last_err}")

    if expected_md5:
        got_md5 = md5_file(dest_path)
        if got_md5.lower() != expected_md5.lower():
            raise IOError(f"MD5 mismatch for {dest_path}: got {got_md5}, expected {expected_md5}")
    got_sha = sha256_file(dest_path)
    if expected_sha256 and got_sha.lower() != expected_sha256.lower():
        raise IOError(f"SHA256 mismatch for {dest_path}: got {got_sha}, expected {expected_sha256}")

    return {
        "path": str(dest_path),
        "size_bytes": dest_path.stat().st_size,
        "sha256": got_sha,
        "cached": False,
    }


def clone_github_repo(gh_repo: str, dest_dir: Path) -> list[dict[str, Any]]:
    repo_dir = dest_dir / "github_repo"
    if (repo_dir / ".git").exists():
        pass
    else:
        if repo_dir.exists():
            shutil.rmtree(repo_dir, ignore_errors=True)
        check_disk_space(100 * 1024 * 1024)
        proc = subprocess.run(
            ["git", "clone", "--depth", "1", f"https://github.com/{gh_repo}.git", str(repo_dir)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git clone failed for {gh_repo}: {proc.stderr.strip()[:300]}")

    files_info = []
    for p in sorted(repo_dir.rglob("*")):
        if p.is_file() and ".git" not in p.parts:
            files_info.append({"path": str(p), "size_bytes": p.stat().st_size})
    return files_info


def download_hf_dataset(hf_repo: str, dest_dir: Path) -> list[dict[str, Any]]:
    hf_dir = dest_dir / "hf_dataset"
    hf_dir.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or None
    snapshot_download(
        repo_id=hf_repo,
        repo_type="dataset",
        local_dir=str(hf_dir),
        token=token,
    )
    files_info = []
    for p in sorted(hf_dir.rglob("*")):
        if p.is_file() and ".cache" not in p.parts and ".huggingface" not in p.parts:
            files_info.append({"path": str(p), "size_bytes": p.stat().st_size})
    return files_info


def sanitize_filename(url: str) -> str:
    parsed = urlparse(url)
    name = unquote(Path(parsed.path).name) or "download.bin"
    return name.replace(" ", "_")


def acquire_one(entry: dict[str, Any], ver_checks: dict[str, Any]) -> dict[str, Any]:
    did = str(entry["dataset_id"])
    subdir = str(entry["raw_subdir"])
    dest_dir = RAW_DIR / subdir / did
    dest_dir.mkdir(parents=True, exist_ok=True)

    downloaded_files: list[dict[str, Any]] = []
    errors: list[str] = []

    # 1. Figshare
    fs = ver_checks.get("figshare")
    if fs and fs.get("ok"):
        for f in fs.get("files", []):
            fname = str(f.get("name") or "figshare_file.bin").replace("/", "_")
            dl = f.get("download_url")
            if dl:
                try:
                    info = download_url_resumable(dl, dest_dir / "figshare" / fname, expected_md5=f.get("md5"))
                    downloaded_files.append(info)
                except Exception as exc:
                    errors.append(f"figshare:{fname}: {exc}")

    # 2. Harvard Dataverse
    dv = ver_checks.get("dataverse")
    if dv and dv.get("ok"):
        for f in dv.get("files", []):
            fname = str(f.get("name") or f"dv_{f.get('id')}.bin").replace("/", "_")
            dl = f.get("download_url")
            if dl:
                try:
                    # Dataverse re-encodes .tab files unless ?format=original is requested
                    try_url = dl + ("?format=original" if fname.endswith(".tab") else "")
                    try:
                        info = download_url_resumable(try_url, dest_dir / "dataverse" / fname, expected_md5=f.get("md5"))
                    except Exception:
                        info = download_url_resumable(dl, dest_dir / "dataverse" / fname)
                    downloaded_files.append(info)
                except Exception as exc:
                    errors.append(f"dataverse:{fname}: {exc}")

    # 3. Mendeley
    md = ver_checks.get("mendeley")
    if md and md.get("ok"):
        for f in md.get("files", []):
            fname = str(f.get("name") or "mendeley_file.bin").replace("/", "_")
            dl = f.get("download_url")
            if dl:
                try:
                    info = download_url_resumable(dl, dest_dir / "mendeley" / fname, expected_sha256=f.get("sha256"))
                    downloaded_files.append(info)
                except Exception as exc:
                    errors.append(f"mendeley:{fname}: {exc}")

    # 4. CSIRO DAP
    cs = ver_checks.get("csiro")
    if cs and cs.get("ok"):
        for f in cs.get("files", []):
            fname = str(f.get("name") or "csiro_file.zip").replace("/", "_")
            dl = f.get("download_url")
            if dl:
                try:
                    info = download_url_resumable(dl, dest_dir / "csiro" / fname)
                    downloaded_files.append(info)
                except Exception as exc:
                    errors.append(f"csiro:{fname}: {exc}")

    # 5. Direct URLs (use canonical url so expiring redirect JWTs are refreshed; sanitize filename from canonical url)
    du = ver_checks.get("direct_urls") or []
    for uinfo in du:
        if uinfo.get("ok"):
            u = uinfo.get("url") or uinfo["final_url"]
            fname = sanitize_filename(u)
            try:
                info = download_url_resumable(u, dest_dir / "direct" / fname)
                downloaded_files.append(info)
            except Exception as exc:
                errors.append(f"direct:{fname}: {exc}")

    if did == "openfda_drug_labels" and (dest_dir / "direct" / "download.json").exists():
        meta = json.loads((dest_dir / "direct" / "download.json").read_text(encoding="utf-8"))
        parts = meta.get("results", {}).get("drug", {}).get("label", {}).get("partitions", [])
        for part in parts:
            pu = part.get("file")
            if pu:
                fname = sanitize_filename(pu)
                try:
                    info = download_url_resumable(pu, dest_dir / "direct" / "partitions" / fname)
                    downloaded_files.append(info)
                except Exception as exc:
                    errors.append(f"openfda:{fname}: {exc}")

    if did == "mimic_iv_ed_demo" and (dest_dir / "direct" / "SHA256SUMS.txt").exists():
        sums_txt = (dest_dir / "direct" / "SHA256SUMS.txt").read_text(encoding="utf-8")
        expected_map = {}
        for line in sums_txt.splitlines():
            parts = line.strip().split()
            if len(parts) == 2:
                expected_map[Path(parts[1]).name] = parts[0]
        for df in downloaded_files:
            p = Path(df["path"])
            if p.name in expected_map:
                if df.get("sha256", "").lower() != expected_map[p.name].lower():
                    errors.append(f"mimic_demo_sha_mismatch:{p.name}")

    # 6. Hugging Face (only if not gated, and skip redundant mirror if official Figshare/Dataverse/Direct already succeeded)
    hf = ver_checks.get("hf")
    has_official_data = any(f["size_bytes"] > 1024 for f in downloaded_files)
    skip_hf_mirror = did in {"ddxplus", "pmc_patients", "ncbi_disease", "mtsamples", "medquad", "medmcqa", "pubmedqa", "medqa"} and has_official_data
    if hf and hf.get("ok") and not hf.get("gated") and not skip_hf_mirror:
        try:
            hf_files = download_hf_dataset(hf["repo_id"], dest_dir)
            downloaded_files.extend(hf_files)
        except Exception as exc:
            errors.append(f"hf:{hf['repo_id']}: {exc}")

    # 7. GitHub (only if access_type is not CREDENTIALED and repo ok)
    gh = ver_checks.get("github")
    if gh and gh.get("ok") and entry.get("access_type") != "CREDENTIALED":
        try:
            gh_files = clone_github_repo(gh["repo"], dest_dir)
            downloaded_files.extend(gh_files)
        except Exception as exc:
            errors.append(f"github:{gh['repo']}: {exc}")

    # 8. Kaggle public ZIP (skip redundant mirror if official source already downloaded)
    kg = ver_checks.get("kaggle")
    skip_kaggle_mirror = did in {"columbia_dskb"} and any(f["size_bytes"] > 1024 for f in downloaded_files)
    if kg and kg.get("ok") and not skip_kaggle_mirror:
        try:
            kname = kg["slug"].split("/")[-1] + ".zip"
            info = download_url_resumable(kg["download_url"], dest_dir / "kaggle" / kname)
            downloaded_files.append(info)
        except Exception as exc:
            errors.append(f"kaggle:{kg['slug']}: {exc}")

    # Compute aggregate stats & SHA256 manifest
    total_bytes = sum(f["size_bytes"] for f in downloaded_files)
    manifest_path = dest_dir / "_acquisition_manifest.json"
    manifest_data = {
        "dataset_id": did,
        "acquired_at": utc_now(),
        "file_count": len(downloaded_files),
        "total_bytes": total_bytes,
        "files": downloaded_files,
        "errors": errors,
    }
    manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")
    manifest_sha = sha256_file(manifest_path)

    return {
        "dataset_id": did,
        "local_path": str(dest_dir),
        "total_bytes": total_bytes,
        "file_count": len(downloaded_files),
        "manifest_sha256": manifest_sha,
        "errors": errors,
    }


def main() -> None:
    ver_all = json.loads((LOGS_DIR / "verification_results.json").read_text(encoding="utf-8"))
    with (REGISTRY_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    reg_by_id = {r["dataset_id"]: r for r in reg_rows}

    state: dict[str, Any] = {}
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))

    # Optional filter via CLI args
    only_ids = set(sys.argv[1:]) if len(sys.argv) > 1 else None

    # Deduplicate shared heavy downloads (e.g. meddialog_en/cn share same HF & GH repo; mts_dialog_clinical_note shares mts_dialog; semigran_triage shares semigran_45)
    shared_alias_map = {
        "meddialog_cn": "meddialog_en",
        "mts_dialog_clinical_note": "mts_dialog",
        "semigran_triage": "semigran_45",
        "mz_4": "muzhi",
        "mz_10": "muzhi",
        "dxy": "muzhi",
        "symcat_sd_90": "muzhi",
        "bodhi_m": "bodhi_s",  # Note: bodhi_m has its own hf_repo ekacare/BODHI-M, only github repo eka-care/BODHI is shared; keep separate!
    }
    # Only alias true identical-source pairs to avoid skipping distinct HF repos
    identical_source_alias = {
        "meddialog_cn": "meddialog_en",
        "mts_dialog_clinical_note": "mts_dialog",
        "semigran_triage": "semigran_45",
        "mz_4": "muzhi",
        "mz_10": "muzhi",
        "dxy": "muzhi",
        "symcat_sd_90": "muzhi",
    }

    # Sort smallest-first so 80+ datasets complete rapidly before large >200 MB transfers
    def _sort_key(e: dict[str, Any]) -> int:
        exp = reg_by_id[str(e["dataset_id"])].get("expected_size_bytes", "")
        if str(e["dataset_id"]) == "openfda_drug_labels":
            return 2_000_000_000
        return int(exp) if str(exp).isdigit() else 1_000_000

    ordered_entries = sorted(CATALOG_ENTRIES, key=_sort_key)

    for entry in ordered_entries:
        did = str(entry["dataset_id"])
        if only_ids and did not in only_ids:
            continue
        row = reg_by_id[did]
        if row["download_status"] not in ("VERIFIED_READY", "DOWNLOADING", "PARTIALLY_DOWNLOADED", "DOWNLOAD_FAILED"):
            continue

        if did in identical_source_alias and identical_source_alias[did] in state:
            parent_did = identical_source_alias[did]
            parent_res = state[parent_did]
            row["local_path"] = parent_res["local_path"]
            row["downloaded_size_bytes"] = str(parent_res["total_bytes"])
            row["SHA256"] = parent_res["manifest_sha256"]
            row["download_status"] = "DOWNLOADED_AND_VERIFIED" if not parent_res["errors"] else "PARTIALLY_DOWNLOADED"
            row["next_required_action"] = "Proceed to extraction and profiling (shared physical archive with " + parent_did + ")"
            print(f"[SHARED] {did} -> {parent_did}")
            continue

        if did in state and not state[did].get("errors") and state[did].get("file_count", 0) > 0:
            prev = state[did]
            row["local_path"] = prev["local_path"]
            row["downloaded_size_bytes"] = str(prev["total_bytes"])
            row["SHA256"] = prev["manifest_sha256"]
            row["download_status"] = "DOWNLOADED_AND_VERIFIED"
            row["next_required_action"] = "Proceed to extraction and profiling"
            print(f"[CACHED] {did}: {prev['file_count']} files, {prev['total_bytes']} bytes")
            continue

        print(f"[ACQUIRING] {did} ...", flush=True)
        ver_checks = ver_all.get(did, {}).get("checks", {})
        try:
            res = acquire_one(entry, ver_checks)
            state[did] = res
            STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

            row["local_path"] = res["local_path"]
            row["downloaded_size_bytes"] = str(res["total_bytes"])
            row["SHA256"] = res["manifest_sha256"]
            if res["file_count"] > 0 and not res["errors"]:
                row["download_status"] = "DOWNLOADED_AND_VERIFIED"
                row["next_required_action"] = "Proceed to extraction and profiling"
            elif res["file_count"] > 0:
                row["download_status"] = "PARTIALLY_DOWNLOADED"
                row["next_required_action"] = f"Resolve partial errors: {'; '.join(res['errors'][:3])}"
            else:
                row["download_status"] = "DOWNLOAD_FAILED"
                row["next_required_action"] = f"Fix download errors: {'; '.join(res['errors'][:3])}"
            print(f"  -> {row['download_status']}: {res['file_count']} files, {res['total_bytes'] / (1024**2):.2f} MB", flush=True)
        except Exception as exc:
            row["download_status"] = "DOWNLOAD_FAILED"
            row["next_required_action"] = f"Exception: {str(exc)[:200]}"
            print(f"  -> FAILED: {exc}", flush=True)

        # Save registry incrementally after every dataset for resume safety
        with (REGISTRY_DIR / "master_dataset_registry.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=REGISTRY_COLUMNS)
            w.writeheader()
            w.writerows(reg_rows)


if __name__ == "__main__":
    main()
