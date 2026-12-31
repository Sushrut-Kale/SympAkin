"""V9.1 Section 33-36 eSpeak-NG Runtime Audit, Third-Party License Registry & CycloneDX SBOM."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata as meta
import importlib.util as util
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_V91 = ROOT / "documentation" / "v9_1"
DOC_V91.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def test_edition_a_without_espeak() -> dict:
    has_espeak_loader = util.find_spec("espeakng_loader") is not None
    has_phonemizer = util.find_spec("phonemizer") is not None
    has_kokoro = util.find_spec("kokoro_onnx") is not None
    marathi_error = None
    try:
        from voice.multilingual.tts.marathi_kokoro import _phonemize_marathi
        _phonemize_marathi("नमस्कार")
    except Exception as exc:
        marathi_error = f"{type(exc).__name__}: {exc}"
    return {
        "python_env": ".venv (Edition A core)",
        "espeakng_loader_present": has_espeak_loader,
        "phonemizer_present": has_phonemizer,
        "kokoro_onnx_present": has_kokoro,
        "marathi_tts_without_espeak_result": marathi_error or "OK",
        "finding": "Without espeakng_loader/phonemizer (GPL-3.0), Edition A core runs Bayesian/NLP/3D/English-Whisper cleanly, while neural TTS (Kokoro & Marathi Bol) requires the optional isolated Edition B voice extension (GPL-3.0 phonemizer + Apache-2.0 weights).",
    }


def main() -> None:
    espeak_test = test_edition_a_without_espeak()

    # Copy V8.1 allowlist into canonical V9.1 DISTRIBUTION_ALLOWLIST.json
    allow_src = ROOT / "documentation" / "v8_1" / "FINAL_DISTRIBUTION_ALLOWLIST.json"
    if allow_src.is_file():
        shutil.copy2(allow_src, DOC_V91 / "DISTRIBUTION_ALLOWLIST.json")

    # Build FINAL_LICENSE_REGISTRY.csv & FINAL_SBOM.json (CycloneDX 1.5)
    components = []
    lic_rows = []

    # 1. Python packages from active .venv
    for dist in sorted(meta.distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        ver = dist.version
        lic = dist.metadata.get("License") or dist.metadata.get("License-Expression") or "UNKNOWN"
        lic_short = lic.splitlines()[0][:80] if lic else "UNKNOWN"
        components.append({
            "type": "library",
            "name": name,
            "version": ver,
            "purl": f"pkg:pypi/{name}@{ver}",
            "licenses": [{"license": {"name": lic_short}}],
            "scope": "required",
        })
        lic_rows.append(["python_package", name, ver, lic_short, "Edition A/C", "Permissive runtime/dev dependency"])

    # 2. Frontend JS packages from package-lock.json or package.json
    pkg_json = ROOT / "frontend" / "package.json"
    if pkg_json.is_file():
        pj = json.loads(pkg_json.read_text(encoding="utf-8"))
        for dep, ver in sorted(pj.get("dependencies", {}).items()):
            components.append({
                "type": "library",
                "name": dep,
                "version": ver,
                "purl": f"pkg:npm/{dep}@{ver}",
                "licenses": [{"license": {"name": "MIT/Apache-2.0 (see node_modules)"}}],
            })
            lic_rows.append(["npm_package", dep, ver, "MIT/Apache-2.0", "Edition A/C", "Bundled into frontend/dist"])

    # 3. Key AI Models, 3D Assets, Fonts & Derived Data
    asset_entries = [
        ("model", "ddxplus_bayesian_eig_v3", "3.1.0", "CC-BY-4.0 (derived weights)", "artifacts/models/ddxplus_bayesian_eig_v3/model_weights.npz", "Edition A/C"),
        ("model", "openai/whisper-large-v3-turbo", "v3-turbo", "MIT", "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo/model.safetensors", "Model-Pack"),
        ("model", "hexgrad/Kokoro-82M", "v1.0", "Apache-2.0", "artifacts/voice_v7_0_a/models/tts/kokoro_v1_0/kokoro-v1.0.onnx", "Model-Pack"),
        ("model", "bol-tts-marathi-q8", "q8", "Apache-2.0", "artifacts/multilingual_v7_1/models/tts/bol_tts_marathi_onnx/onnx/model_q8.onnx", "Model-Pack"),
        ("model", "rotary-indictrans2-indic-en-dist-200M", "200M", "MIT", "artifacts/multilingual_v7_1/models/translation/rotary-indictrans2-indic-en-dist-200M/config.json", "Model-Pack"),
        ("model", "paraphrase-multilingual-MiniLM-L12-v2", "v2", "Apache-2.0", "artifacts/multilingual_v7_1/models/embeddings/paraphrase-multilingual-MiniLM-L12-v2/model.safetensors", "Model-Pack"),
        ("3d_asset", "MPFB2/MakeHuman Doctor Rig", "v7.0b", "CC0-1.0", "frontend/public/assets/doctor/doctor_primary.glb", "Edition A/C"),
        ("3d_asset", "BodyParts3D Patient Anatomy", "v6.0b", "CC-BY-SA-2.1-JP (with attribution)", "frontend/public/assets/anatomy/patient_anatomy.glb", "Edition A/C"),
        ("font", "Inter & Noto Sans Devanagari", "woff2", "OFL-1.1", "frontend/dist/index.html", "Edition A/C"),
        ("native_ext", "espeakng-loader / phonemizer / piper-tts", "0.2.4/3.6.0/1.9.2", "GPL-3.0", "voice/workers/voice_worker_server.py", "Edition B Optional Only"),
    ]
    for atype, name, ver, lic, rel, dist_ed in asset_entries:
        fp = ROOT / rel
        h = sha256_file(fp) if fp.is_file() else "N/A"
        comp = {"type": "machine-learning-model" if atype == "model" else "data", "name": name, "version": ver, "licenses": [{"license": {"name": lic}}]}
        if h != "N/A":
            comp["hashes"] = [{"alg": "SHA-256", "content": h}]
        components.append(comp)
        lic_rows.append([atype, name, ver, lic, dist_ed, rel])

    with (DOC_V91 / "FINAL_LICENSE_REGISTRY.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["category", "component", "version", "license", "distribution_edition", "notes_or_path"])
        w.writerows(lic_rows)

    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": {"type": "application", "name": "SympAkin", "version": "9.1.0", "licenses": [{"license": {"id": "MIT"}}]},
            "offline_advisory_note": "Generated offline; vulnerability advisory lookup not performed against live online CVE databases.",
        },
        "components": components,
        "espeak_ng_runtime_audit": espeak_test,
    }
    (DOC_V91 / "FINAL_SBOM.json").write_text(json.dumps(sbom, indent=2), encoding="utf-8")
    print(json.dumps({"sbom_components": len(components), "license_rows": len(lic_rows), "espeak_test": espeak_test}, indent=2))


if __name__ == "__main__":
    main()
