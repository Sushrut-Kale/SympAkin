"""Phase A: Historical integrity audit & pre-edit source snapshot manifest for SympAkin V8.0."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
OUT = ROOT / "artifacts" / "system_v8_0" / "manifests" / "historical_snapshot_audit.json"
OUT.parent.mkdir(parents=True, exist_ok=True)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def check_file(rel: str, expected_sha: str | None = None, category: str = "historical") -> dict[str, Any]:
    p = ROOT / rel
    if not p.is_file():
        return {"path": rel, "category": category, "exists": False, "status": "MISSING"}
    actual = sha256(p)
    sz = p.stat().st_size
    if expected_sha:
        status = "VERIFIED_MATCH" if actual.lower() == expected_sha.lower() else "HASH_MISMATCH"
    else:
        status = "HASH_RECORDED"
    return {"path": rel, "category": category, "exists": True, "size_bytes": sz, "sha256": actual, "expected_sha256": expected_sha, "status": status}


def main() -> int:
    v71_man = json.loads((ROOT / "documentation/v7_1/MULTILINGUAL_RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    v71_demo_rel = str(Path(v71_man["demo_mp4"]["mp4_path"]).relative_to(ROOT))
    v71_demo_sha = v71_man["demo_mp4"].get("sha256")

    records = [
        # Frozen V3.1 Bayesian/EIG artifacts (MUST remain unchanged)
        check_file("artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json", category="frozen_v3_1"),
        check_file("documentation/v3_1/FINAL_SYSTEM_STATUS_V3_1.json", category="historical_manifest"),
        check_file("documentation/v5_0_e_r/FINAL_REMEDIATION_STATUS_V5_0_E_R.json", category="historical_manifest"),
        check_file("documentation/v6_0_c/FINAL_FRONTEND_STATUS_V6_0_C.json", category="historical_manifest"),
        check_file("documentation/v7_0_a/SPEECH_MODEL_LICENSE_REGISTRY.json", category="historical_manifest"),
        check_file("documentation/v7_0_b/FINAL_DIGITAL_HUMAN_STATUS_V7_0_B.json", category="historical_manifest"),
        check_file("documentation/v7_1/FINAL_MULTILINGUAL_STATUS_V7_1.json", category="historical_manifest"),
        check_file("documentation/v7_1/V7_1_ACCEPTANCE_GATES.json", category="historical_manifest"),
        check_file("documentation/v7_1/MULTILINGUAL_RELEASE_MANIFEST.json", category="historical_manifest"),
        check_file(v71_demo_rel, expected_sha=v71_demo_sha, category="historical_recording"),
        check_file("artifacts/digital_human_v7_0_b/recordings/v7_0_b_digital_human_demo.mp4", category="historical_recording"),
        check_file("artifacts/models/ddxplus_bayesian_eig_v3/model_weights.npz", category="frozen_v3_1"),
        check_file("artifacts/models/ddxplus_bayesian_eig_v3/model_manifest.json", category="frozen_v3_1"),
        # Pre-V8.0 source snapshot hashes (legitimately evolving during V8.0)
        check_file("nlp/multilingual/context/assertion_and_context.py", category="source_pre_v8"),
        check_file("nlp/multilingual/entity_recognition/extractor.py", category="source_pre_v8"),
        check_file("nlp/multilingual/terminology/lexicon_seed.py", category="source_pre_v8"),
        check_file("nlp/multilingual/terminology/build_registry.py", category="source_pre_v8"),
        check_file("nlp/multilingual/translation/local_translator.py", category="source_pre_v8"),
        check_file("nlp/multilingual/transliteration/transliterator.py", category="source_pre_v8"),
        check_file("nlp/multilingual/language_detection/lid.py", category="source_pre_v8"),
        check_file("voice/multilingual/tts/marathi_kokoro.py", category="source_pre_v8"),
        check_file("voice/workers/voice_worker_server.py", category="source_pre_v8"),
        check_file("backend/app/api/v1/routes.py", category="source_pre_v8"),
    ]
    # Verify all model files in frozen V3.1 directory
    for p in sorted((ROOT / "artifacts/models/ddxplus_bayesian_eig_v3").glob("*")):
        if p.is_file() and p.name not in ("ddxplus_metadata.json", "ddxplus_nb_model.npz"):
            records.append(check_file(str(p.relative_to(ROOT)).replace("\\", "/"), category="frozen_v3_1"))

    # Verify V7.1 acquisition manifest SHA-256 samples
    acq = json.loads((ROOT / "artifacts/multilingual_v7_1/manifests/acquisition_manifest_v7_1.json").read_text(encoding="utf-8"))
    acq_checked = 0
    acq_mismatches = 0
    for art in acq.get("artifacts", []):
        for fe in art.get("files", []):
            fp = ROOT / fe["file"]
            if fp.is_file() and fe.get("bytes", 0) <= 100_000_000:
                actual = sha256(fp)
                acq_checked += 1
                if actual != fe.get("sha256"):
                    acq_mismatches += 1
                    records.append({"path": fe["file"], "category": "v7_1_artifact", "exists": True, "status": "HASH_MISMATCH", "sha256": actual, "expected_sha256": fe.get("sha256")})

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "historical_records_checked": len(records),
        "missing_files": [r["path"] for r in records if not r.get("exists", True)],
        "hash_mismatches": [r["path"] for r in records if r.get("status") == "HASH_MISMATCH"],
        "v7_1_small_artifact_files_verified": acq_checked,
        "v7_1_small_artifact_mismatches": acq_mismatches,
        "records": records,
    }
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"HIST_AUDIT_DONE: checked={len(records)} missing={summary['missing_files']} mismatches={summary['hash_mismatches']} v71_verified={acq_checked}/{acq_mismatches}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
