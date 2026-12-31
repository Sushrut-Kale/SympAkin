"""Build and stage SympAkin V9.0.0 Controlled Research Release artifacts under releases/v9.0.0/."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REL_DIR = ROOT / "releases" / "v9.0.0"
PORTABLE_NAME = "SympAkin-V9.0.0-Research-Portable"
PORTABLE_STAGE = REL_DIR / "portable" / PORTABLE_NAME


def sha256_file(p: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def copy_tree_filtered(src: Path, dst: Path, ignore_names: set[str] | None = None) -> int:
    ignore_names = ignore_names or {"__pycache__", ".pytest_cache", "node_modules", ".git"}
    count = 0
    if not src.exists():
        return 0
    for dirpath, dirnames, filenames in os.walk(src):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in ignore_names]
        rel = dp.relative_to(src)
        out_dir = dst / rel
        out_dir.mkdir(parents=True, exist_ok=True)
        for fn in filenames:
            if fn.endswith((".pyc", ".pyo")):
                continue
            s_fp = dp / fn
            d_fp = out_dir / fn
            shutil.copy2(s_fp, d_fp)
            count += 1
    return count


def zip_directory(src_dir: Path, zip_path: Path, base_in_zip: str | None = None) -> dict:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    files_added = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fp in sorted(src_dir.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(src_dir)
                arcname = f"{base_in_zip}/{rel.as_posix()}" if base_in_zip else rel.as_posix()
                zf.write(fp, arcname)
                files_added += 1
    return {
        "zip_path": str(zip_path),
        "files": files_added,
        "bytes": zip_path.stat().st_size,
        "sha256": sha256_file(zip_path),
    }


def write_licenses(lic_dir: Path) -> None:
    lic_dir.mkdir(parents=True, exist_ok=True)
    allow_src = ROOT / "documentation" / "v8_1" / "FINAL_DISTRIBUTION_ALLOWLIST.json"
    if allow_src.is_file():
        shutil.copy2(allow_src, lic_dir / "ALLOWLIST_V9_0.json")
    (lic_dir / "CLINICAL_DISCLAIMER.txt").write_text(
        "SYMPAKIN V9.0.0 — CONTROLLED RESEARCH RELEASE\n"
        "Research and educational decision-support prototype only.\n"
        "NOT a licensed physician, NOT a medical device, and NOT clinically validated.\n"
        "Clinical blockers GATE_57 (0/750 clinician NLP reviews), GATE_58 (4 emergency rules pending clinician sign-off),\n"
        "and GATE_59 (0 prospective clinical evaluations) remain OPEN.\n"
        "All processing executes locally on-device with zero external AI APIs or patient data transmission.\n",
        encoding="utf-8",
    )
    (lic_dir / "GPL_SOURCE_OFFER.txt").write_text(
        "WRITTEN OFFER FOR OPTIONAL GPL-3.0 VOICE PHONEMIZATION COMPONENTS (Edition B)\n"
        "Edition A (SympAkin-V9.0.0-Research-Portable) excludes GPL-3.0 binaries (espeak-ng, espeakng-loader, phonemizer, piper-tts).\n"
        "Where optional Edition B GPL-3.0 voice phonemization components are distributed in an isolated subprocess worker,\n"
        "corresponding source code for espeak-ng, espeakng-loader, phonemizer, and piper-tts is available under GPL-3.0\n"
        "from their upstream repositories and archived source bundles upon written request for at least 3 years.\n",
        encoding="utf-8",
    )
    (lic_dir / "THIRD_PARTY_NOTICES.md").write_text(
        "# Third-Party Notices — SympAkin V9.0.0\n\n"
        "- **Core Reasoning & Backend:** Python / FastAPI / NumPy / SciPy / DuckDB / PyArrow / LightGBM / scikit-learn (MIT / BSD / Apache-2.0)\n"
        "- **Frontend & 3D:** React / Three.js / @react-three/fiber / Tailwind CSS / Inter & Noto Sans Devanagari fonts (MIT / OFL-1.1)\n"
        "- **3D Character & Anatomy Assets:** MPFB2 / MakeHuman CC0 & BodyParts3D CC-BY-SA-2.1-JP (with attribution)\n"
        "- **ASR / TTS / MT / Embeddings:** OpenAI Whisper-large-v3-turbo (MIT), Kokoro-82M & Bol Marathi Q8 (Apache-2.0), IndicTrans2-200M (MIT), MiniLM / Marathi-SBERT (Apache-2.0)\n"
        "- **DDXPlus Derived Weights:** CC-BY-4.0 attribution (Fansi Tchango et al., NeurIPS 2022)\n"
        "- **Optional Isolated Voice Extension (Edition B only):** espeak-ng / phonemizer / piper-tts (GPL-3.0, isolated subprocess)\n",
        encoding="utf-8",
    )


def stage_portable() -> dict:
    if PORTABLE_STAGE.exists():
        shutil.rmtree(PORTABLE_STAGE)
    PORTABLE_STAGE.mkdir(parents=True, exist_ok=True)

    # Top-level launcher & configs
    for fname in ["Start-SympAkin.bat", "pyproject.toml", "requirements_v3_1.lock.txt", ".env.example"]:
        src = ROOT / fname
        if src.is_file():
            shutil.copy2(src, PORTABLE_STAGE / fname)
    (PORTABLE_STAGE / "scripts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "scripts" / "launch_sympakin.py", PORTABLE_STAGE / "scripts" / "launch_sympakin.py")
    copy_tree_filtered(ROOT / "configs", PORTABLE_STAGE / "configs")

    # Python runtime packages (excluding tests & caches)
    for pkg in ["backend", "ml", "voice"]:
        copy_tree_filtered(ROOT / pkg, PORTABLE_STAGE / pkg, ignore_names={"__pycache__", ".pytest_cache", "tests"})
    # For nlp/, exclude tests and large raw training data corpora, then copy runtime terminology parquets
    copy_tree_filtered(ROOT / "nlp", PORTABLE_STAGE / "nlp", ignore_names={"__pycache__", ".pytest_cache", "tests", "data", "checkpoints_old"})
    term_src = ROOT / "nlp" / "data" / "terminology"
    term_dst = PORTABLE_STAGE / "nlp" / "data" / "terminology"
    if term_src.is_dir():
        term_dst.mkdir(parents=True, exist_ok=True)
        for fp in term_src.iterdir():
            if fp.is_file() and fp.suffix in (".parquet", ".json"):
                shutil.copy2(fp, term_dst / fp.name)

    # Production built frontend
    copy_tree_filtered(ROOT / "frontend" / "dist", PORTABLE_STAGE / "frontend" / "dist")

    # Core runtime artifacts (V3.1 frozen Bayesian/EIG + V5.0 reasoning + lightweight indexes)
    core_art_dirs = [
        "artifacts/models/ddxplus_bayesian_eig_v3",
        "artifacts/association_v5_0_b",
        "artifacts/probabilistic_v5_0_c",
        "artifacts/multi_engine_v5_0_d",
        "artifacts/reasoning_v5_0_a",
        "artifacts/snapshot_v2_frozen",
        "artifacts/multilingual_v7_1/indexes",
        "artifacts/system_v8_0/indexes",
    ]
    for rel in core_art_dirs:
        copy_tree_filtered(ROOT / rel, PORTABLE_STAGE / rel)

    for rel_file in [
        "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json",
        "artifacts/system_v8_0/evaluation/asr_independent_evaluation.json",
    ]:
        sf = ROOT / rel_file
        if sf.is_file():
            df = PORTABLE_STAGE / rel_file
            df.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sf, df)

    write_licenses(PORTABLE_STAGE / "licenses")

    # Manifests & per-file SHA256SUMS inside portable stage
    man_dir = PORTABLE_STAGE / "manifests"
    man_dir.mkdir(parents=True, exist_ok=True)
    sums = []
    file_count = 0
    total_bytes = 0
    for fp in sorted(PORTABLE_STAGE.rglob("*")):
        if fp.is_file() and fp.parent != man_dir:
            rel = fp.relative_to(PORTABLE_STAGE).as_posix()
            sums.append(f"{sha256_file(fp)}  {rel}")
            file_count += 1
            total_bytes += fp.stat().st_size
    (man_dir / "PORTABLE_SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    rel_manifest = {
        "release_id": "SYMPAKIN_V9_0_0_RESEARCH",
        "edition": "Edition A — Standard Research Portable Core (Permissive)",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": file_count,
        "total_bytes": total_bytes,
        "offline_only": True,
        "default_rate_limit_per_minute": 120,
        "clinical_blockers": ["GATE_57", "GATE_58", "GATE_59"],
    }
    (man_dir / "RELEASE_MANIFEST_V9_0_0.json").write_text(json.dumps(rel_manifest, indent=2), encoding="utf-8")
    return rel_manifest


def build_developer_source_zip() -> dict:
    src_stage = REL_DIR / "_tmp_dev_src"
    if src_stage.exists():
        shutil.rmtree(src_stage)
    src_stage.mkdir(parents=True, exist_ok=True)
    for fname in ["Start-SympAkin.bat", "pyproject.toml", "requirements_v3_1.lock.txt", "requirements_v4_0_c_train.lock.txt", ".env.example", ".gitignore"]:
        sf = ROOT / fname
        if sf.is_file():
            shutil.copy2(sf, src_stage / fname)
    for d in ["backend", "ml", "voice", "configs", "scripts"]:
        copy_tree_filtered(ROOT / d, src_stage / d)
    copy_tree_filtered(ROOT / "nlp", src_stage / "nlp", ignore_names={"__pycache__", ".pytest_cache", "data"})
    copy_tree_filtered(ROOT / "frontend" / "src", src_stage / "frontend" / "src")
    for fn in ["package.json", "package-lock.json", "tsconfig.json", "vite.config.ts", "index.html", "playwright.config.ts"]:
        sf = ROOT / "frontend" / fn
        if sf.is_file():
            (src_stage / "frontend").mkdir(parents=True, exist_ok=True)
            shutil.copy2(sf, src_stage / "frontend" / fn)
    write_licenses(src_stage / "licenses")
    res = zip_directory(src_stage, REL_DIR / "SympAkin-V9.0.0-Developer-Source.zip", base_in_zip="SympAkin-V9.0.0-Developer-Source")
    shutil.rmtree(src_stage, ignore_errors=True)
    return res


def build_model_pack_manifest_and_zip() -> dict:
    mp_stage = REL_DIR / "_tmp_model_pack"
    if mp_stage.exists():
        shutil.rmtree(mp_stage)
    mp_stage.mkdir(parents=True, exist_ok=True)
    model_dirs = [
        ("whisper_large_v3_turbo_asr", "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo"),
        ("kokoro_v1_0_tts", "artifacts/voice_v7_0_a/models/tts/kokoro_v1_0"),
        ("silero_vad", "artifacts/voice_v7_0_a/models/vad"),
        ("bol_tts_marathi_q8", "artifacts/multilingual_v7_1/models/tts/bol_tts_marathi_onnx"),
        ("indictrans2_mt", "artifacts/multilingual_v7_1/models/translation/rotary-indictrans2-indic-en-dist-200M"),
        ("multilingual_semantic", "artifacts/multilingual_v7_1/models/embeddings/paraphrase-multilingual-MiniLM-L12-v2"),
    ]
    manifest_packs = []
    for pack_id, rel in model_dirs:
        s = ROOT / rel
        if not s.exists():
            continue
        if pack_id == "bol_tts_marathi_q8":
            copy_tree_filtered(s, mp_stage / rel, ignore_names={"__pycache__", ".cache"})
            fp32 = mp_stage / rel / "onnx" / "model.onnx"
            if fp32.is_file():
                fp32.unlink()
        else:
            copy_tree_filtered(s, mp_stage / rel, ignore_names={"__pycache__", ".cache"})
        files = [fp for fp in (mp_stage / rel).rglob("*") if fp.is_file()]
        manifest_packs.append({
            "pack_id": pack_id,
            "relative_path": rel,
            "file_count": len(files),
            "bytes": sum(f.stat().st_size for f in files),
        })
    (mp_stage / "MODEL_PACK_MANIFEST.json").write_text(
        json.dumps({"release_id": "SYMPAKIN_V9_0_0_RESEARCH", "packs": manifest_packs}, indent=2),
        encoding="utf-8",
    )
    res = zip_directory(mp_stage, REL_DIR / "SympAkin-V9.0.0-Model-Pack.zip", base_in_zip="SympAkin-V9.0.0-Model-Pack")
    shutil.rmtree(mp_stage, ignore_errors=True)
    return {"manifest": manifest_packs, "zip": res}


def main() -> None:
    REL_DIR.mkdir(parents=True, exist_ok=True)
    portable_meta = stage_portable()
    portable_zip = zip_directory(PORTABLE_STAGE, REL_DIR / f"{PORTABLE_NAME}.zip", base_in_zip=PORTABLE_NAME)
    dev_zip = build_developer_source_zip()
    model_pack = build_model_pack_manifest_and_zip()

    summary = {
        "release_id": "SYMPAKIN_V9_0_0_RESEARCH",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "portable_stage": portable_meta,
        "portable_zip": portable_zip,
        "developer_source_zip": dev_zip,
        "model_pack": model_pack,
        "windows_setup_exe": {
            "status": "BLOCKED",
            "reason": "Inno Setup (iscc), NSIS (makensis), and WiX (candle/wix) toolchains are not installed, and unsigned compiled executables are blocked by WDAC policy.",
        },
    }
    (REL_DIR / "RELEASE_STAGING_REPORT_V9_0.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
