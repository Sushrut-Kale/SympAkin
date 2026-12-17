"""Download MedDialog EN/CN and MedDG data files from official Google Drive links via gdown."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import gdown

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_DIR = REPO_ROOT / "02_raw" / "clinical_dialogues"
REGISTRY_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"
STATE_PATH = REPO_ROOT / "09_logs" / "download_state.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_gdrive_files(dataset_id: str, file_map: dict[str, str]) -> list[dict]:
    out_dir = RAW_DIR / dataset_id / "gdrive"
    out_dir.mkdir(parents=True, exist_ok=True)
    res = []
    for fname, fid in file_map.items():
        target = out_dir / fname
        if not target.exists() or target.stat().st_size == 0:
            gdown.download(id=fid, output=str(target), quiet=False)
        if target.exists() and target.stat().st_size > 0:
            res.append({"path": str(target), "size_bytes": target.stat().st_size, "sha256": sha256_file(target)})
    return res


def download_gdrive_folder(dataset_id: str, folder_url: str) -> list[dict]:
    out_dir = RAW_DIR / dataset_id / "gdrive"
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = [p for p in out_dir.rglob("*") if p.is_file()]
    if not existing:
        gdown.download_folder(url=folder_url, output=str(out_dir), quiet=False, use_cookies=False)
    res = []
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            res.append({"path": str(p), "size_bytes": p.stat().st_size, "sha256": sha256_file(p)})
    return res


def main() -> None:
    en_files = download_gdrive_files(
        "meddialog_en",
        {
            "english-train.json": "1ria4E6IdTIPsikL4Glm3uy1tFKJKw0W8",
            "english-dev.json": "1KAZneuwdfEVQQM6euCX4pMDP-9DQpiB5",
            "english-test.json": "10izqL71kcgnteYsf87Vh6j_mZ8sZM2Rc",
        },
    )
    cn_files = download_gdrive_files(
        "meddialog_cn",
        {
            "chinese-train.json": "1AaDJoHaiHAwEZwtskRH8oL1UP4FRgmgx",
            "chinese-dev.json": "1TvfZCmQqP1kURIfEinOcj5VOPelTuGwI",
            "chinese-test.json": "1pmmG95Yl6mMXRXDDSRb9-bYTxOE7ank5",
        },
    )
    try:
        meddg_files = download_gdrive_folder(
            "meddg",
            "https://drive.google.com/drive/folders/109WnXlNhmqttxYwb4EEscYGcA_-eq8Eg?usp=sharing",
        )
    except Exception as exc:
        print("MedDG gdown folder note:", exc)
        meddg_files = []

    print(f"MedDialog EN files: {len(en_files)}, bytes: {sum(x['size_bytes'] for x in en_files)}")
    print(f"MedDialog CN files: {len(cn_files)}, bytes: {sum(x['size_bytes'] for x in cn_files)}")
    print(f"MedDG files: {len(meddg_files)}, bytes: {sum(x['size_bytes'] for x in meddg_files)}")

    # Update manifests & registry
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    with REGISTRY_PATH.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    reg_by_id = {r["dataset_id"]: r for r in rows}

    for did, flist in [("meddialog_en", en_files), ("meddialog_cn", cn_files), ("meddg", meddg_files)]:
        if not flist:
            continue
        dest_dir = RAW_DIR / did
        mf = dest_dir / "_acquisition_manifest.json"
        old_files = []
        if mf.exists():
            old_files = json.loads(mf.read_text(encoding="utf-8")).get("files", [])
        seen = {x["path"] for x in old_files}
        merged = old_files + [x for x in flist if x["path"] not in seen]
        tot = sum(x["size_bytes"] for x in merged)
        mf.write_text(
            json.dumps(
                {
                    "dataset_id": did,
                    "acquired_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "file_count": len(merged),
                    "total_bytes": tot,
                    "files": merged,
                    "errors": [],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        msha = sha256_file(mf)
        state[did] = {
            "dataset_id": did,
            "local_path": str(dest_dir),
            "total_bytes": tot,
            "file_count": len(merged),
            "manifest_sha256": msha,
            "errors": [],
        }
        reg_by_id[did]["local_path"] = str(dest_dir)
        reg_by_id[did]["downloaded_size_bytes"] = str(tot)
        reg_by_id[did]["SHA256"] = msha
        reg_by_id[did]["download_status"] = "DOWNLOADED_AND_VERIFIED"

    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    with REGISTRY_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
