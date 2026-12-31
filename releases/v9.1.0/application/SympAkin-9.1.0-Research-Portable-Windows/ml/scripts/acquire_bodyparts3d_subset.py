"""Acquire curated licensed BodyParts3D CC BY-SA 2.1 JP STL meshes and verify SHA-256 + UBERON lookup."""

from __future__ import annotations

import csv
import hashlib
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import duckdb

OUT_DIR = Path("S:/SympAkin/artifacts/assets_staging/bodyparts3d")
STL_DIR = OUT_DIR / "stl"
STL_DIR.mkdir(parents=True, exist_ok=True)

BASE_RAW = "https://raw.githubusercontent.com/Kevin-Mattheus-Moerman/BodyParts3D/main/assets/BodyParts3D_data/stl"

CURATED_PARTS: dict[str, list[tuple[str, str]]] = {
    "skeletal": [
        ("FMA52734", "Frontal bone"),
        ("FMA52735", "Occipital bone"),
        ("FMA52738", "Right temporal bone"),
        ("FMA52739", "Left temporal bone"),
        ("FMA52788", "Right parietal bone"),
        ("FMA52789", "Left parietal bone"),
        ("FMA52748", "Mandible"),
        ("FMA53649", "Right maxilla"),
        ("FMA53650", "Left maxilla"),
        ("FMA12521", "Third cervical vertebra"),
        ("FMA12522", "Fourth cervical vertebra"),
        ("FMA12523", "Fifth cervical vertebra"),
        ("FMA12524", "Sixth cervical vertebra"),
        ("FMA12525", "Seventh cervical vertebra"),
        ("FMA10014", "Ninth thoracic vertebra"),
        ("FMA10037", "Tenth thoracic vertebra"),
        ("FMA10059", "Eleventh thoracic vertebra"),
        ("FMA10081", "Twelfth thoracic vertebra"),
        ("FMA13072", "First lumbar vertebra"),
        ("FMA13073", "Second lumbar vertebra"),
        ("FMA13074", "Third lumbar vertebra"),
        ("FMA13075", "Fourth lumbar vertebra"),
        ("FMA13076", "Fifth lumbar vertebra"),
        ("FMA16202", "Sacrum"),
        ("FMA7487", "Body of sternum"),
        ("FMA13322", "Right clavicle"),
        ("FMA13323", "Left clavicle"),
        ("FMA13395", "Right scapula"),
        ("FMA13396", "Left scapula"),
        ("FMA7857", "Right first rib"),
        ("FMA7987", "Left first rib"),
        ("FMA7882", "Right second rib"),
        ("FMA8012", "Left second rib"),
        ("FMA7909", "Right third rib"),
        ("FMA8039", "Left third rib"),
        ("FMA7957", "Right fourth rib"),
        ("FMA8148", "Left fourth rib"),
        ("FMA8066", "Right fifth rib"),
        ("FMA8093", "Left fifth rib"),
        ("FMA8175", "Right sixth rib"),
        ("FMA8202", "Left sixth rib"),
        ("FMA8229", "Right seventh rib"),
        ("FMA8256", "Left seventh rib"),
        ("FMA8283", "Right eighth rib"),
        ("FMA8310", "Left eighth rib"),
        ("FMA8364", "Right ninth rib"),
        ("FMA8391", "Left ninth rib"),
        ("FMA8445", "Right tenth rib"),
        ("FMA8472", "Left tenth rib"),
        ("FMA16586", "Right hip bone"),
        ("FMA16587", "Left hip bone"),
        ("FMA23130", "Right humerus"),
        ("FMA23131", "Left humerus"),
        ("FMA23464", "Right radius"),
        ("FMA23465", "Left radius"),
        ("FMA23467", "Right ulna"),
        ("FMA23468", "Left ulna"),
        ("FMA24474", "Right femur"),
        ("FMA24475", "Left femur"),
        ("FMA24486", "Right patella"),
        ("FMA24487", "Left patella"),
        ("FMA24477", "Right tibia"),
        ("FMA24478", "Left tibia"),
        ("FMA24480", "Right fibula"),
        ("FMA24481", "Left fibula"),
    ],
    "organs": [
        ("FMA7394", "Trachea"),
        ("FMA7131", "Esophagus"),
        ("FMA7274", "Wall of heart"),
        ("FMA7333", "Upper lobe of right lung"),
        ("FMA7383", "Middle lobe of right lung"),
        ("FMA7337", "Lower lobe of right lung"),
        ("FMA7370", "Upper lobe of left lung"),
        ("FMA7371", "Lower lobe of left lung"),
        ("FMA7197", "Liver"),
        ("FMA7202", "Gallbladder"),
        ("FMA7148", "Stomach"),
        ("FMA7196", "Spleen"),
        ("FMA7204", "Right kidney"),
        ("FMA7205", "Left kidney"),
        ("FMA15900", "Urinary bladder"),
    ],
    "muscular": [
        ("FMA13408", "Right sternocleidomastoid"),
        ("FMA13409", "Left sternocleidomastoid"),
        ("FMA33586", "Descending part of right trapezius"),
        ("FMA33587", "Descending part of left trapezius"),
        ("FMA79979", "Sternocostal part of right pectoralis major"),
        ("FMA79980", "Sternocostal part of left pectoralis major"),
        ("FMA34682", "Acromial part of right deltoid"),
        ("FMA34683", "Acromial part of left deltoid"),
        ("FMA37684", "Short head of right biceps brachii"),
        ("FMA37685", "Short head of left biceps brachii"),
        ("FMA13377", "Right rectus abdominis"),
        ("FMA13378", "Left rectus abdominis"),
        ("FMA13336", "Right external oblique"),
        ("FMA13337", "Left external oblique"),
        ("FMA13358", "Right latissimus dorsi"),
        ("FMA13359", "Left latissimus dorsi"),
        ("FMA22328", "Right gluteus maximus"),
        ("FMA22329", "Left gluteus maximus"),
        ("FMA38928", "Right rectus femoris"),
        ("FMA38929", "Left rectus femoris"),
        ("FMA45957", "Medial head of right gastrocnemius"),
        ("FMA45958", "Medial head of left gastrocnemius"),
    ],
}


def download_one(layer: str, fma_id: str, label: str) -> dict:
    dest = STL_DIR / f"{fma_id}.stl"
    url = f"{BASE_RAW}/{fma_id}.stl"
    if not dest.is_file() or dest.stat().st_size == 0:
        req = urllib.request.Request(url, headers={"User-Agent": "SympAkin-Research"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            dest.write_bytes(resp.read())
    data = dest.read_bytes()
    return {
        "layer": layer,
        "fma_id": fma_id,
        "label": label,
        "url": url,
        "local_path": str(dest),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main() -> None:
    stls_available = {
        x.strip().split("/")[-1].replace(".stl", "")
        for x in (OUT_DIR / "stl_paths.txt").read_text(encoding="utf-8-sig").splitlines()
        if x.strip()
    }
    tasks = []
    for layer, items in CURATED_PARTS.items():
        for fid, lbl in items:
            if fid in stls_available:
                tasks.append((layer, fid, lbl))
            else:
                print(f"SKIP missing {fid} ({lbl})")

    records = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(download_one, layer, fid, lbl) for layer, fid, lbl in tasks]
        for fut in as_completed(futs):
            records.append(fut.result())

    records.sort(key=lambda r: (r["layer"], r["fma_id"]))
    manifest = {
        "source_project": "BodyParts3D (c) The Database Center for Life Science",
        "repository": "https://github.com/Kevin-Mattheus-Moerman/BodyParts3D",
        "license": "CC-BY-SA-2.1-JP",
        "license_url": "http://lifesciencedb.jp/bp3d/info_en/license/index.html",
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": len(records),
        "records": records,
    }
    (OUT_DIR / "bodyparts3d_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Downloaded {len(records)} BodyParts3D STLs cleanly.")

    # Query verified UBERON concepts for our regional taxonomy
    con = duckdb.connect()
    terms = [
        "head", "scalp", "forehead", "eye", "ear", "nose", "mouth", "jaw", "face",
        "throat", "neck", "shoulder", "chest", "pectoral region", "breast",
        "abdomen", "epigastrium", "hypochondrium", "iliac region", "flank",
        "back", "scapular region", "lumbar region", "upper arm", "elbow", "forearm",
        "wrist", "hand", "palm of hand", "finger", "pelvis", "hip", "buttock",
        "thigh", "knee", "lower leg", "calf", "ankle", "foot", "toe", "heart",
        "lung", "liver", "stomach", "kidney", "spleen", "trachea", "esophagus",
        "sternum", "clavicle", "rib", "skull", "femur", "humerus", "groin"
    ]
    uberon_hits = {}
    for t in terms:
        res = con.execute(
            "SELECT anatomy_id, canonical_name FROM 'S:/SympAkin/nlp/data/terminology/anatomy_lexicon.parquet' "
            "WHERE lower(canonical_name) = ? OR lower(canonical_name) LIKE ? LIMIT 3",
            [t.lower(), f"%{t.lower()}%"],
        ).fetchall()
        uberon_hits[t] = [{"anatomy_id": r[0], "canonical_name": r[1]} for r in res]
    (OUT_DIR / "uberon_lookup.json").write_text(json.dumps(uberon_hits, indent=2), encoding="utf-8")
    print("Wrote uberon_lookup.json with", len(uberon_hits), "terms.")


if __name__ == "__main__":
    main()
