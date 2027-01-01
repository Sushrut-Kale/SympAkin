"""Build a local Windows core candidate from explicitly selected runtime inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "9.1.1rc1"
FILENAME = f"SympAkin-{VERSION}-Windows-Core.zip"
SOURCE_DIRS = ("backend/app", "backend/configs", "ml", "nlp", "voice", "configs")
EXCLUDED = {"tests", "__pycache__", ".pytest_cache", "data", "scripts", "evaluation", "experiments", "notebooks", "checkpoints_old"}
MODEL = "artifacts/models/ddxplus_bayesian_eig_v3"
INDEXES = (
    "artifacts/multilingual_v7_1/indexes/anatomy_localization_registry.json",
    "artifacts/multilingual_v7_1/indexes/medical_question_localization_registry.json",
    "artifacts/multilingual_v7_1/indexes/multilingual_terminology_registry.json",
    "artifacts/system_v8_0/indexes/categorical_value_localization_registry.json",
    "artifacts/system_v8_0/indexes/question_localization_audited_v8_0.json",
)

def collect_files() -> list[Path]:
    selected = {ROOT / s for s in (
        "Start-SympAkin.bat", "scripts/launch_sympakin.py", "pyproject.toml",
        "requirements_v3_1.lock.txt", "LICENSE", "backend/__init__.py",
        "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json",
        f"{MODEL}/model_manifest.json", f"{MODEL}/ddxplus_metadata.json", f"{MODEL}/model_weights.npz",
        *INDEXES,
    )}
    for name in SOURCE_DIRS:
        for path in (ROOT / name).rglob("*"):
            if path.is_file() and path.suffix in {".py", ".yaml", ".yml", ".json"} and not EXCLUDED.intersection(path.relative_to(ROOT).parts):
                selected.add(path)
    dist = ROOT / "frontend/dist"
    if not (dist / "index.html").is_file():
        raise FileNotFoundError("Build the frontend before packaging")
    selected.update(p for p in dist.rglob("*") if p.is_file())
    return sorted(selected)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "releases" / VERSION / "application")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sums = []
    with TemporaryDirectory(dir=args.output) as staging:
        output = Path(staging) / FILENAME
        with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=5) as z:
            def write(name: str, data: bytes) -> None:
                z.writestr(name, data)
                sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
            for p in collect_files():
                write(p.relative_to(ROOT).as_posix(), p.read_bytes())
            write("configs/portable-core.json", json.dumps({"version": VERSION, "terminology_mode":"curated", "optional_neural_workers":"external local installation"}).encode())
            write("START-HERE.txt", (
                "SympAkin controlled research core. Use synthetic cases only.\n"
                "Install a local Python 3.13 environment, then run from this directory:\n"
                "  py -3.13 -m venv .venv\n"
                "  .venv\\Scripts\\python.exe -m pip install -r requirements_v3_1.lock.txt\n"
                "  Start-SympAkin.bat\n"
                "Installation needs cached wheels or access to a package index. The application runs on loopback.\n"
                "The core uses the frozen Bayesian model and curated text rules. Neural speech, research-only terminology, "
                "and auxiliary research model weights require the full local research installation.\n"
                "Keep third-party notices in frontend/dist/assets.\n"
            ).encode())
            z.writestr("SHA256SUMS.txt", "\n".join(sums)+"\n")
        with ZipFile(output) as z:
            for row in z.read("SHA256SUMS.txt").decode().splitlines():
                expected, name = row.split("  ", 1)
                if hashlib.sha256(z.read(name)).hexdigest() != expected: raise ValueError(name)
        output.replace(args.output / FILENAME)
    print(f"Verified {len(sums)} payload files in {args.output / FILENAME}")

if __name__ == "__main__":
    main()
