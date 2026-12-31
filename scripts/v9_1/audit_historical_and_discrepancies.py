"""V9.1 Historical Integrity Verification, Protected Hashes & 15-Item V9.0 Discrepancy Audit."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_V91 = ROOT / "documentation" / "v9_1"
ARCHIVE_ROOT = Path(r"S:\SympAkin-Archive")
DOC_V91.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def verify_historical_baselines() -> dict:
    baselines = {}
    checks = [
        ("V2_FROZEN", ROOT / "artifacts/snapshot_v2_frozen/frozen_snapshot_manifest.json"),
        ("V3_1_BAYESIAN", ROOT / "artifacts/models/ddxplus_bayesian_eig_v3/model_manifest.json"),
        ("V4_0_E_EVAL", ROOT / "documentation/v4_0_e/FINAL_NLP_STATUS_V4_0_E.json"),
        ("V4_0_E_R_REM", ROOT / "documentation/v4_0_e_r/FINAL_REMEDIATION_STATUS_V4_0_E_R.json"),
        ("V5_0_E_EVAL", ROOT / "documentation/v5_0_e/FINAL_EVALUATION_STATUS_V5_0_E.json"),
        ("V5_0_E_R_REM", ROOT / "documentation/v5_0_e_r/FINAL_REMEDIATION_STATUS_V5_0_E_R.json"),
        ("V6_0_C_FRONT", ROOT / "documentation/v6_0_c/FINAL_FRONTEND_STATUS_V6_0_C.json"),
        ("V7_0_B_DH", ROOT / "documentation/v7_0_b/FINAL_DIGITAL_HUMAN_STATUS_V7_0_B.json"),
        ("V7_1_ML", ROOT / "documentation/v7_1/FINAL_MULTILINGUAL_STATUS_V7_1.json"),
        ("V8_0_SYS", ROOT / "documentation/v8_0/FINAL_SYSTEM_STATUS_V8_0.json"),
        ("V8_0_WORKLOAD_FAIL", ROOT / "artifacts/system_v8_0/benchmarks/sustained_workload_v8_0.json"),
        ("V8_1_RC1", ROOT / "documentation/v8_1/FINAL_RELEASE_CANDIDATE_STATUS_V8_1.json"),
        ("V9_0_REL", ROOT / "documentation/v9_0/FINAL_RELEASE_STATUS_V9_0.json"),
        ("V9_0_GATES", ROOT / "documentation/v9_0/V9_0_ACCEPTANCE_GATES.json"),
    ]
    for name, p in checks:
        baselines[name] = {
            "exists": p.is_file(),
            "path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "bytes": p.stat().st_size if p.is_file() else 0,
        }

    # Verify frozen V3.1 Bayesian/EIG weights hash
    v3_man_p = ROOT / "artifacts/models/ddxplus_bayesian_eig_v3/model_manifest.json"
    v3_man = json.loads(v3_man_p.read_text(encoding="utf-8"))
    v3_weights_p = ROOT / "artifacts/models/ddxplus_bayesian_eig_v3" / v3_man["artifact_file"]
    v3_actual_sha = sha256_file(v3_weights_p)
    v3_hash_match = v3_actual_sha == v3_man["artifact_checksum"]

    # Verify V8.0 sustained workload failure preserved honestly
    v80_wl_p = ROOT / "artifacts/system_v8_0/benchmarks/sustained_workload_v8_0.json"
    v80_wl = json.loads(v80_wl_p.read_text(encoding="utf-8")) if v80_wl_p.is_file() else {}

    # Verify V9.0 archive checksums
    arch_sums_p = ARCHIVE_ROOT / "ARCHIVE_SHA256SUMS.txt"
    arch_count = len([l for l in arch_sums_p.read_text(encoding="utf-8").splitlines() if l.strip()]) if arch_sums_p.is_file() else 0

    report = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "baselines": baselines,
        "frozen_v3_1_weights": {
            "file": str(v3_weights_p.relative_to(ROOT)).replace("\\", "/"),
            "expected_sha256": v3_man["artifact_checksum"],
            "actual_sha256": v3_actual_sha,
            "match": v3_hash_match,
        },
        "v8_0_historical_failure_preserved": {
            "file": "artifacts/system_v8_0/benchmarks/sustained_workload_v8_0.json",
            "exists": v80_wl_p.is_file(),
            "preserved_pass_flag": v80_wl.get("pass"),
        },
        "archive_baseline": {
            "archive_root": str(ARCHIVE_ROOT),
            "checksum_entries": arch_count,
        },
    }
    (DOC_V91 / "HISTORICAL_INTEGRITY_REPORT.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Protected files manifest
    protected_paths = [
        "artifacts/models/ddxplus_bayesian_eig_v3/model_weights.npz",
        "artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json",
        "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json",
        "medical_data_repository/01_registry/master_dataset_registry.csv",
        "medical_data_repository/01_registry/license_registry.csv",
    ]
    prot_list = []
    for rel in protected_paths:
        fp = ROOT / rel
        if fp.is_file():
            prot_list.append({"path": rel, "bytes": fp.stat().st_size, "sha256": sha256_file(fp)})
    (DOC_V91 / "PROTECTED_FILES_MANIFEST.json").write_text(
        json.dumps({"generated_at_utc": datetime.now(timezone.utc).isoformat(), "protected_files": prot_list}, indent=2),
        encoding="utf-8",
    )
    return report


def write_discrepancy_register() -> list[dict]:
    rows = [
        ("V9_DISC_01", "HIGH", "All 167 Python tests execution timing", "78+45+7+14+20=164 ran pre-cleanup; only 3 V9.0 tests ran post-cleanup.", "Execute ALL 167 Python tests across .venv/.venv_nlp/.venv_voice post-cleanup in V9.1.", "IN_PROGRESS"),
        ("V9_DISC_02", "HIGH", "Portable package dependency on dev .venv", "V9.0 relocation test used S:\\SympAkin\\.venv\\Scripts\\python.exe.", "Document explicit Python 3.11/3.13 prerequisite + isolated venv setup or standalone env test.", "REMEDIATING"),
        ("V9_DISC_03", "MEDIUM", "Portable package HF cache isolation", "Tests ran with HF_HUB_OFFLINE=1; verify clean HOME/HF_HOME isolation.", "Test relocated package with HF_HOME/USERPROFILE redirected to empty temp dir.", "REMEDIATING"),
        ("V9_DISC_04", "HIGH", "Edition A TTS dependency on excluded eSpeak-NG", "kokoro-onnx and marathi_kokoro import espeakng_loader/phonemizer (GPL-3.0) which Edition A excluded.", "Test Edition A without espeakng_loader; restrict TTS to Edition B or explicit user-installed eSpeak-NG.", "REMEDIATING"),
        ("V9_DISC_05", "MEDIUM", "License & SBOM audit completeness", "V9.0 had allowlist JSON; lacked full CycloneDX/SPDX SBOM.", "Generate FINAL_SBOM.json + FINAL_LICENSE_REGISTRY.csv covering Py/JS/models/3D/fonts.", "IN_PROGRESS"),
        ("V9_DISC_06", "HIGH", "Active repo historical clutter & storage increase", "V9.0 after_gb (108.76 GB) exceeded before_gb (106.90 GB) because releases/v9.0.0 stayed inside S:/SympAkin.", "Archive historical non-runtime V2-V9.0 artifacts/media to S:/SympAkin-Archive & clean caches/old releases.", "IN_PROGRESS"),
        ("V9_DISC_07", "MEDIUM", "Archive copy vs move verification", "129 staging files were copied & verified; verify remaining historical clutter is moved/removed safely.", "Consolidate S:/SympAkin-Archive structure and verify zero redundant duplicates remain.", "IN_PROGRESS"),
        ("V9_DISC_08", "HIGH", "Actual disk space recovery", "Moving files on same drive S: does not free S: space unless deleted after external verification.", "Permanently delete verified duplicates/caches/superseded V9.0 staging after archiving.", "IN_PROGRESS"),
        ("V9_DISC_09", "MEDIUM", "900s packaged workload continuity", "V9.0 workload spanned 15879.1s wall-clock (131 cycles) due to system sleep; V9.1 requires continuous 3600s HW + 900s LR.", "Run fresh continuous 3600s HW and 900s LR packaged workloads.", "PLANNED"),
        ("V9_DISC_10", "MEDIUM", "Clean installation feature coverage", "Verify all routes, 3D doctor, anatomy, confirmation, multilingual, and diagnostics from clean isolated package.", "Run full Playwright + API clean environment suite on V9.1 portable package.", "PLANNED"),
        ("V9_DISC_11", "LOW", "Unnecessary training data in V9.0 release packages", "V9.0 Portable excluded nlp/data training JSONLs and kept only nlp/data/terminology/*.parquet.", "Verify V9.1 portable ZIP excludes all training/eval corpora.", "VERIFIED"),
        ("V9_DISC_12", "MEDIUM", "Native library OS-level offline verification", "V9.0 relied on HF_HUB_OFFLINE=1 + Python flags rather than OS-level socket/firewall inspection.", "Execute OS-level netstat/process connection audit during live packaged run.", "PLANNED"),
        ("V9_DISC_13", "MEDIUM", "Documentation accuracy vs implemented version", "V9.0 docs reflected 9.0.0; V9.1 requires 9.1.0 identity, academic report, manuscript, 20-24 slide PPTX, portfolio.", "Update all version strings to 9.1.0 and generate verified academic & portfolio packages.", "IN_PROGRESS"),
        ("V9_DISC_14", "MEDIUM", "Final demonstration video MP4 vs WebM", "ffmpeg.exe was blocked by WDAC; SympAkin-Final-Demo.webm (42.9 MB) captured.", "Preserve continuous WebM & check permitted MP4/media tooling honestly under WDAC.", "DOCUMENTED"),
        ("V9_DISC_15", "LOW", "Windows Setup.exe installer toolchain", "iscc/makensis/wix/candle absent and unsigned EXEs blocked by WDAC.", "Keep installer gate BLOCKED honestly; deliver verified portable ZIP + Start-SympAkin.bat.", "DOCUMENTED_BLOCKED"),
    ]
    out_p = DOC_V91 / "FINAL_DISCREPANCY_REGISTER.csv"
    with out_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["discrepancy_id", "severity", "topic", "evidence", "remediation", "status"])
        for r in rows:
            w.writerow(r)
    return [dict(zip(["id", "severity", "topic", "evidence", "remediation", "status"], r)) for r in rows]


if __name__ == "__main__":
    rep = verify_historical_baselines()
    discs = write_discrepancy_register()
    print(json.dumps({"v3_1_hash_match": rep["frozen_v3_1_weights"]["match"], "v8_0_fail_preserved": rep["v8_0_historical_failure_preserved"]["preserved_pass_flag"], "archive_entries": rep["archive_baseline"]["checksum_entries"], "discrepancies": len(discs)}, indent=2))
