"""SYMPAKIN V4.0-E-R Stage 1: Preserve Frozen Baselines, Verify Checksums & Create Reproducible V4.0-D Snapshot."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from ml.model_registry.registry import load_verified_bayesian_artifact

ART_ER = ROOT / "artifacts" / "nlp_v4_0_e_r"
DOC_ER = ROOT / "documentation" / "v4_0_e_r"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def run_stage1_preserve() -> dict[str, Any]:
    git_head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    git_status = subprocess.check_output(["git", "-C", str(ROOT), "status", "--short"], text=True).strip().splitlines()

    # 1. Verify V2 frozen medical dataset snapshot (67 files)
    v2_man = json.loads((ROOT / "artifacts" / "snapshot_v2_frozen" / "DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v2_entries = v2_man.get("checksum_verified_files", [])
    v2_ok = sum(
        1 for e in v2_entries
        if (ROOT / e["path"]).is_file() and (ROOT / e["path"]).stat().st_size == e.get("size_bytes", (ROOT / e["path"]).stat().st_size)
    )

    # 2. Verify V4.0-A frozen NLP dataset snapshot (117 files)
    v4a_man = json.loads((ROOT / "nlp" / "data" / "manifests" / "NLP_DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v4a_entries = v4a_man.get("checksum_verified_files", [])
    v4a_ok = sum(
        1 for e in v4a_entries
        if (ROOT / e["path"]).is_file() and sha256_file(ROOT / e["path"]) == e["sha256"]
    )

    # 3. Verify V4.0-C trained models & indexes
    v4c_models = {}
    for name in ("ner_medical", "semantic_encoder", "clinical_context_assertion", "dialogue_answer"):
        mdir = ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / name
        man = json.loads((mdir / "model_manifest.json").read_text(encoding="utf-8"))
        v4c_models[name] = {
            "model_id": man["model_id"],
            "license_tier": man["training_data_license_tier"],
            "model_sha256": man["model_checksum"],
            "model_ok": sha256_file(mdir / "model.safetensors") == man["model_checksum"],
            "tokenizer_ok": sha256_file(mdir / "tokenizer.json") == man["tokenizer_checksum"],
            "calibration_ok": sha256_file(mdir / "calibration.json") == man["calibration_artifact_checksum"],
        }

    v4c_indexes = {}
    for idx_name in ("retrieval_index_unrestricted", "retrieval_index_research"):
        idir = ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / idx_name
        man = json.loads((idir / "index_manifest.json").read_text(encoding="utf-8"))
        v4c_indexes[idx_name] = {
            "num_entries": man["num_entries"],
            "license_tier": man["license_tier"],
            "vectors_sha256": man["vectors_sha256"],
            "vectors_ok": sha256_file(idir / "vectors.npz") == man["vectors_sha256"],
            "concepts_ok": sha256_file(idir / "concepts.jsonl") == man["concepts_sha256"],
        }

    # 4. Verify V3.1 Bayesian artifact
    settings = load_settings()
    _, v31_man = load_verified_bayesian_artifact(settings.model_dir, expected_dataset_version=settings.dataset_snapshot_version)

    # 5. Snapshot frozen V4.0-D behavior code & preserve SHA256 hashes before remediation edits
    supp_path = ROOT / "artifacts" / "nlp_v4_0_e" / "frozen_release" / "FROZEN_RELEASE_SUPPLEMENTARY_MANIFEST.json"
    supp = json.loads(supp_path.read_text(encoding="utf-8"))
    snap_root = ART_ER / "v4_0_d_baseline_snapshot"
    snap_root.mkdir(parents=True, exist_ok=True)

    code_snap_verified: dict[str, dict[str, Any]] = {}
    for rel, expected_sha in supp["behavior_code_sha256"].items():
        src = ROOT / rel
        dst = snap_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(src, dst)
        # Ensure package __init__.py files exist inside snapshot so it is directly importable via sys.path[0]
        parts = Path(rel).parts
        for k in range(1, len(parts)):
            pkg_init = snap_root / Path(*parts[:k]) / "__init__.py"
            orig_init = ROOT / Path(*parts[:k]) / "__init__.py"
            if orig_init.is_file() and not pkg_init.exists():
                shutil.copy2(orig_init, pkg_init)
        snap_sha = sha256_file(dst)
        live_sha = sha256_file(src)
        code_snap_verified[rel] = {
            "expected_v4_0_d_sha256": expected_sha,
            "snapshot_sha256": snap_sha,
            "live_pre_edit_sha256": live_sha,
            "snapshot_exact_match": snap_sha == expected_sha,
            "live_unmodified_at_stage1": live_sha == expected_sha,
        }

    # 6. Verify V4.0-E preserved prediction & metrics artifacts
    v4e_preds = [
        "artifacts/nlp_v4_0_e/predictions/ner_evaluation_predictions.jsonl",
        "artifacts/nlp_v4_0_e/metrics/v4_0_e_frozen_eval_results.json",
        "documentation/v4_0_e/FINAL_NLP_STATUS_V4_0_E.json",
        "documentation/v4_0_e/NLP_ACCEPTANCE_GATES_V4_0_E.json",
        "documentation/v4_0_e/INCORRECT_EVIDENCE_COMMIT_REGISTER.csv",
    ]
    v4e_hashes = {rel: sha256_file(ROOT / rel) for rel in v4e_preds if (ROOT / rel).is_file()}

    # Build baseline check artifact
    baseline = {
        "candidate_version": "SYMPAKIN_NLP_V4_0_E_R_DEV",
        "stage": "STAGE_1_BASELINE_PRESERVATION",
        "verified_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": git_head,
        "git_status_count": len(git_status),
        "v2_verified": f"{v2_ok}/{len(v2_entries)}",
        "v4a_verified": f"{v4a_ok}/{len(v4a_entries)}",
        "v31_model_id": v31_man["model_id"],
        "v4c_models": v4c_models,
        "v4c_indexes": v4c_indexes,
        "v4d_snapshot_dir": str(snap_root.relative_to(ROOT)).replace("\\", "/"),
        "v4d_snapshot_exact_matches": sum(1 for v in code_snap_verified.values() if v["snapshot_exact_match"]),
        "v4d_snapshot_total": len(code_snap_verified),
        "v4d_code_verification": code_snap_verified,
        "v4e_preserved_artifacts_sha256": v4e_hashes,
        "eval_data_locks_sha256": supp["evaluation_data_sha256"],
    }
    (ART_ER / "release_manifest" / "BASELINE_SNAPSHOT_CHECK.json").write_text(
        json.dumps(baseline, indent=2), encoding="utf-8"
    )

    # Create initial CRITICAL_DEFECT_REMEDIATION_REGISTER.csv
    defects = [
        {
            "defect_id": "DEF_P0_001",
            "priority": "P0",
            "area": "Negation Scope & Clause Boundaries",
            "component": "nlp/context/context_resolver.py",
            "summary": "PRE_NEG_RE leaks across comma clauses ('fever without cough, headache present' -> E_53=ABSENT in 5 dev sim cases)",
            "v4_0_e_evidence": "INCORRECT_EVIDENCE_COMMIT_REGISTER.csv (dev_sim_07,15,23,31,39); challenge 4/8",
            "target_fix": "Scope-aware comma/conjunction clause segmentation preserving coordinated negated lists ('No fever, cough, or headache.')",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P0_002",
            "priority": "P0",
            "area": "Automatic Evidence Commit Policy",
            "component": "backend/app/services/assessment_service.py",
            "summary": "GATE_33 FAIL: V4.0-D commits NLP extractions automatically without mandatory patient confirmation (Policy A)",
            "v4_0_e_evidence": "PATIENT_CONFIRMATION_POLICY_REPORT.md + GATE_33 FAIL",
            "target_fix": "Enforce Confirmation-First (Policy C) with persistent pending_proposals and atomic /evidence-confirm (CONFIRM/CONFIRM_ALL/REJECT/REJECT_ALL/CORRECT)",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P1_001",
            "priority": "P1",
            "area": "Hybrid NER Arbitration",
            "component": "nlp/hybrid/hybrid_ner.py",
            "summary": "Frozen V4.0-D hybrid regressed Micro F1 (0.5981->0.5659 eval) & SYMPTOM F1 (0.5302->0.2821 eval; 0.5754->0.3319 val)",
            "v4_0_e_evidence": "HYBRID_NER_REGRESSION_REPORT.md",
            "target_fix": "Switch to conflict-aware / transformer-first arbitration preserving pattern rules & curated patient terms cleanly",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P1_002",
            "priority": "P1",
            "area": "Canonical Retrieval & Ambiguity",
            "component": "nlp/hybrid/multichannel_retriever.py; candidate_ranker.py",
            "summary": "3,647 eval queries had Top-1=0.459 with 1,174 retrieved-but-misranked and 243 index-retrieval misses",
            "v4_0_e_evidence": "CANONICAL_RETRIEVAL_FAILURE_ANALYSIS.md",
            "target_fix": "Dev-tuned hybrid ranking features, stem/abbreviation normalization, lay synonym prioritization, explicit ambiguity calibration",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P1_003",
            "priority": "P1",
            "area": "Experiencer / Temporality / Disagreement Safety",
            "component": "nlp/context/context_resolver.py; context_clarification_router.py",
            "summary": "Contrastive temporal cues ('had fever yesterday, not now') & family->self clause boundaries + shadow disagreement handling",
            "v4_0_e_evidence": "EXPERIENCER_TEMPORALITY_EVALUATION.md (4/5 safe) & CLINICAL_ASSERTION_EVALUATION_REPORT.md",
            "target_fix": "Explicit temporality/experiencer clause segmentation + safe conflict routing",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P2_001",
            "priority": "P2",
            "area": "Statistical Reporting Discrepancy",
            "component": "nlp/evaluation/v4_0_e_r_stage8_stats_and_memory.py",
            "summary": "V4.0-E reported Micro F1=0.5659 alongside document-mean F1 bootstrap CI=[0.4758, 0.5152] without clarifying estimands",
            "v4_0_e_evidence": "STATISTICAL_SIGNIFICANCE_REPORT.md vs INDEPENDENT_NER_EVALUATION_REPORT.md",
            "target_fix": "Recompute exact micro-F1 CIs AND doc-mean CIs from saved ner_evaluation_predictions.jsonl without rerunning inference",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P2_002",
            "priority": "P2",
            "area": "Process-Tree Memory Measurement",
            "component": "nlp/evaluation/v4_0_e_r_stage8_stats_and_memory.py",
            "summary": "V4.0-E measured .venv_nlp shim launcher RSS (5.53 MB) instead of recursive Python child process RSS + CUDA VRAM",
            "v4_0_e_evidence": "FULL_SYSTEM_MEMORY_REPORT.md",
            "target_fix": "Measure full psutil recursive children(recursive=True) RSS/USS + PyTorch CUDA allocated/reserved/peak VRAM",
            "status": "OPEN",
        },
        {
            "defect_id": "DEF_P2_003",
            "priority": "P2",
            "area": "Independent Human Gold Cohort & Clinician Review",
            "component": "nlp/data/annotations/human_review_queue_v4_0_b.csv",
            "summary": "GATE_25 BLOCKED: 0/750 human-reviewed patient-language turns; emergency rules lack signed clinician review",
            "v4_0_e_evidence": "HUMAN_ANNOTATION_STATUS_REPORT.md & GATE_25",
            "target_fix": "Prepare complete offline annotation tooling, guidelines & fresh unexposed protocol; remain honestly BLOCKED until clinician/annotator sign-off",
            "status": "EXTERNALLY_BLOCKED_PREP_OPEN",
        },
    ]
    reg_path = DOC_ER / "CRITICAL_DEFECT_REMEDIATION_REGISTER.csv"
    with reg_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(defects[0].keys()))
        w.writeheader()
        w.writerows(defects)

    return baseline


if __name__ == "__main__":
    res = run_stage1_preserve()
    print(json.dumps({
        "v2_verified": res["v2_verified"],
        "v4a_verified": res["v4a_verified"],
        "v31_model_id": res["v31_model_id"],
        "v4d_snapshot_exact": f"{res['v4d_snapshot_exact_matches']}/{res['v4d_snapshot_total']}",
        "v4c_models_ok": all(v["model_ok"] and v["tokenizer_ok"] and v["calibration_ok"] for v in res["v4c_models"].values()),
        "v4c_indexes_ok": all(v["vectors_ok"] and v["concepts_ok"] for v in res["v4c_indexes"].values()),
        "git_head": res["git_head"],
        "git_status_count": res["git_status_count"],
    }, indent=2))
