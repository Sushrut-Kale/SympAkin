"""Generate V9.0 eSpeak-NG GPL-3.0 Dependency Audit & Medical Data Distribution Registry."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_V9 = ROOT / "documentation" / "v9_0"
DOC_V9.mkdir(parents=True, exist_ok=True)


def build_espeak_audit() -> dict:
    audit = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "subject": "eSpeak-NG / Phonemizer / Piper-TTS GPL-3.0 Dependency & Distribution Audit",
        "runtime_packages": [
            {
                "package": "espeakng-loader",
                "version": "0.2.4",
                "effective_license": "GPL-3.0 (bundles espeak-ng.dll and espeak-ng-data)",
                "used_by": ["kokoro-onnx", "voice/multilingual/tts/marathi_kokoro.py"],
                "process_boundary": "Isolated loopback voice worker process (voice/workers/voice_worker_server.py)",
                "edition_a_included": False,
                "edition_b_included": True,
                "notes": "Excluded from permissive-core Edition A; included in Edition B / optional GPL-3.0 voice extension with GPL-3.0 license text and written source offer.",
            },
            {
                "package": "phonemizer",
                "version": "3.6.0",
                "effective_license": "GPL-3.0",
                "used_by": ["voice/multilingual/tts/marathi_kokoro.py"],
                "process_boundary": "Isolated loopback voice worker process",
                "edition_a_included": False,
                "edition_b_included": True,
                "notes": "Invoked only inside voice worker subprocess over HTTP loopback.",
            },
            {
                "package": "piper-tts",
                "version": "1.9.2",
                "effective_license": "GPL-3.0-or-later",
                "used_by": ["voice/tts/tts_engine.py (PiperTtsEngine fallback)"],
                "process_boundary": "Isolated loopback voice worker process",
                "edition_a_included": False,
                "edition_b_included": True,
                "notes": "Excluded from Edition A; Piper voices (CC-BY-NC / CC-BY-SA) also excluded from standard distribution.",
            },
            {
                "package": "kokoro-onnx",
                "version": "0.7.0",
                "effective_license": "MIT / Apache-2.0 wrapper + Kokoro-82M Apache-2.0 ONNX weights",
                "used_by": ["voice/tts/tts_engine.py (KokoroTtsEngine)"],
                "process_boundary": "Isolated loopback voice worker process",
                "edition_a_included": True,
                "edition_b_included": True,
                "notes": "Kokoro-82M weights are Apache-2.0; runtime G2P delegates to espeakng-loader when installed.",
            },
        ],
        "compliant_distribution_strategy": {
            "decision": "SEPARATED_SUBPROCESS_AND_EDITION_B_ISOLATION",
            "edition_a_behavior": "Core medical reasoning, NLP, 3D doctor/anatomy, and local Whisper ASR operate with permissive/Apache-2.0/MIT components. TTS voice synthesis requires optional Edition B GPL-3.0 voice phonemization pack or user-installed eSpeak-NG.",
            "edition_b_requirements": [
                "Include full GPL-3.0 license text (licenses/GPL-3.0.txt).",
                "Include written source-code offer for espeak-ng, espeakng-loader, phonemizer, and piper-tts (licenses/GPL_SOURCE_OFFER.txt).",
                "Keep voice worker strictly isolated as a separate OS process communicating over authenticated loopback HTTP.",
            ],
        },
        "status": "AUDITED_AND_COMPLIANT",
    }
    (DOC_V9 / "ESPEAK_NG_DEPENDENCY_AUDIT.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    md = [
        "# eSpeak-NG / Phonemizer / Piper-TTS Dependency & License Audit (V9.0)",
        "",
        f"- **Generated (UTC):** {audit['generated_at_utc']}",
        f"- **Decision:** `{audit['compliant_distribution_strategy']['decision']}`",
        "",
        "## Runtime Dependency Graph",
        "| Package | Version | Effective License | Used By | Edition A | Edition B |",
        "|---|---|---|---|---|---|",
    ]
    for p in audit["runtime_packages"]:
        md.append(
            f"| `{p['package']}` | {p['version']} | {p['effective_license']} | {', '.join(p['used_by'])} | "
            f"{'Yes' if p['edition_a_included'] else 'No (Optional)'} | {'Yes' if p['edition_b_included'] else 'No'} |"
        )
    md += [
        "",
        "## Distribution Compliance Controls",
        "1. `voice_worker_server.py` runs as a separate OS process over authenticated `127.0.0.1` loopback HTTP, never imported in-process by the FastAPI reasoning backend.",
        "2. Edition A (`Research-Portable` permissive core) excludes `espeakng-loader`, `phonemizer`, and `piper-tts` binaries.",
        "3. Edition B / Full Research Voice Extension ships `GPL-3.0.txt` and `GPL_SOURCE_OFFER.txt` alongside `espeakng-loader`, `phonemizer`, and `piper-tts`.",
    ]
    (DOC_V9 / "ESPEAK_NG_DEPENDENCY_AUDIT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return audit


def build_medical_data_registry() -> dict:
    master_p = ROOT / "medical_data_repository" / "01_registry" / "master_dataset_registry.csv"
    license_p = ROOT / "medical_data_repository" / "01_registry" / "license_registry.csv"
    master_rows = {r["dataset_id"]: r for r in csv.DictReader(master_p.open(encoding="utf-8"))}
    lic_rows = list(csv.DictReader(license_p.open(encoding="utf-8")))

    out_p = DOC_V9 / "MEDICAL_DATA_DISTRIBUTION_REGISTRY.csv"
    counts = {"EXCLUDED_FROM_DIST": 0, "RESEARCH_DIST_WITH_ATTRIBUTION": 0, "DERIVED_FROZEN_MODEL_ONLY": 0}
    fieldnames = [
        "dataset_id",
        "canonical_dataset_name",
        "category",
        "access_type",
        "license",
        "commercial_use_status",
        "research_use_status",
        "redistribution_status",
        "v9_distribution_decision",
        "rationale",
    ]
    with out_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for lr in lic_rows:
            did = lr["dataset_id"]
            mr = master_rows.get(did, {})
            redist = lr.get("redistribution_status", "UNKNOWN")
            access = lr.get("access_type", "UNKNOWN")
            if access != "PUBLIC_OPEN" or redist in ("PROHIBITED", "PROHIBITED_FOR_COMMERCIAL", "UNKNOWN", "NO_DERIVATIVES", "CHECK_SPECIFIC_TERMS", "ALLOWED_SHARE_ALIKE"):
                decision = "EXCLUDED_FROM_DIST"
                rationale = f"access={access}, redistribution={redist} -> raw data excluded from V9.0 distributable packages; retained in local research repo only."
            elif did == "ddxplus":
                decision = "DERIVED_FROZEN_MODEL_ONLY"
                rationale = "CC-BY-4.0; V9.0 distributes frozen derived V3.1 Bayesian/EIG weights & metadata with attribution rather than raw 1.3M patient-case corpus."
            else:
                decision = "RESEARCH_DIST_WITH_ATTRIBUTION"
                rationale = f"PUBLIC_OPEN & {redist}; eligible for Edition C source/research reference with attribution."
            counts[decision] += 1
            w.writerow({
                "dataset_id": did,
                "canonical_dataset_name": lr.get("canonical_dataset_name", mr.get("canonical_dataset_name", "")),
                "category": mr.get("category", ""),
                "access_type": access,
                "license": lr.get("license", ""),
                "commercial_use_status": lr.get("commercial_use_status", ""),
                "research_use_status": lr.get("research_use_status", ""),
                "redistribution_status": redist,
                "v9_distribution_decision": decision,
                "rationale": rationale,
            })
    return {"total_datasets": len(lic_rows), "counts": counts}


if __name__ == "__main__":
    a = build_espeak_audit()
    m = build_medical_data_registry()
    print(json.dumps({"espeak_audit": a["status"], "medical_data_registry": m}, indent=2))
