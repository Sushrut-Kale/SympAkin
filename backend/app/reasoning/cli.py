"""Stage 17: Offline Multi-Engine Research CLI for SYMPAKIN V5.0-D (Section 58)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from backend.app.config.settings import load_settings
from backend.app.reasoning.capability_registry import discover_engine_capabilities
from backend.app.reasoning.configuration import ROOT, load_v5_0_d_config, sanitize_json
from backend.app.reasoning.engine_router import route_engines
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from backend.app.reasoning.runtime_monitor import snapshot_process_tree_memory
from backend.app.reasoning.schemas import ResearchMode
from backend.app.services.assessment_service import AssessmentService


def _safe_print_json(payload: Any, export_path: str | None = None) -> None:
    out_str = json.dumps(sanitize_json(payload), indent=2)
    if export_path:
        p = Path(export_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out_str, encoding="utf-8")
    try:
        print(out_str, flush=True)
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        os._exit(0)


def main() -> None:
    parser = argparse.ArgumentParser(description="SYMPAKIN V5.0-D Offline Multi-Engine Medical Research CLI")
    parser.add_argument(
        "--action",
        required=True,
        choices=[
            "status",
            "engines",
            "capabilities",
            "inspect-bridge",
            "route",
            "infer",
            "questions",
            "session-demo",
            "explain",
            "resources",
        ],
    )
    parser.add_argument("--mode", default="LEGACY_BAYESIAN", choices=[m.value for m in ResearchMode])
    parser.add_argument("--license-profile", default="unrestricted", choices=["unrestricted", "research_only"])
    parser.add_argument("--cohort", type=int, default=4, choices=[0, 1, 2, 3, 4])
    parser.add_argument("--explicit-setting", default=None)
    parser.add_argument("--age", type=float, default=42.0)
    parser.add_argument("--sex", default="M")
    parser.add_argument("--chief-complaint", default="chest pain and fever")
    parser.add_argument("--present", action="append", default=[], help="Confirmed PRESENT evidence/symptom ID (repeatable)")
    parser.add_argument("--absent", action="append", default=[], help="Confirmed ABSENT evidence/symptom ID (repeatable)")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--export-json", default=None)
    args = parser.parse_args()

    cfg = load_v5_0_d_config()
    docs_dir = ROOT / "documentation" / "v5_0_d"

    if args.action == "status":
        st_path = docs_dir / "FINAL_MULTI_ENGINE_STATUS_V5_0_D.json"
        if st_path.is_file():
            _safe_print_json(json.loads(st_path.read_text(encoding="utf-8")), args.export_json)
        else:
            caps = discover_engine_capabilities()
            _safe_print_json(
                {
                    "release_id": cfg["release_id"],
                    "default_research_mode": cfg["default_research_mode"],
                    "activation_policy": cfg["activation_policy"],
                    "registered_engines_count": len(caps),
                    "engine_ids": sorted(caps.keys()),
                },
                args.export_json,
            )
        return

    if args.action == "engines":
        caps = discover_engine_capabilities()
        _safe_print_json(
            [
                {
                    "engine_id": eid,
                    "prediction_task": spec.prediction_task,
                    "score_type": spec.score_type.value,
                    "supported_disease_count": spec.supported_disease_count,
                    "license": spec.license,
                    "population_scope": spec.population_scope,
                    "clinical_setting": spec.clinical_setting,
                    "evaluation_status": spec.evaluation_status,
                    "activation_status": spec.activation_status,
                }
                for eid, spec in sorted(caps.items())
            ],
            args.export_json,
        )
        return

    if args.action == "capabilities":
        caps = discover_engine_capabilities()
        _safe_print_json({k: v.model_dump(mode="json") for k, v in sorted(caps.items())}, args.export_json)
        return

    if args.action == "inspect-bridge":
        import pandas as pd
        cw_p = ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_223_evidence_crosswalk.parquet"
        dis_p = ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_49_disease_identity_bridge.parquet"
        cw = pd.read_parquet(cw_p)
        dis = pd.read_parquet(dis_p)
        _safe_print_json(
            {
                "evidence_crosswalk_rows": len(cw),
                "mapping_quality_counts": {str(k): int(v) for k, v in cw["bridge_classification"].value_counts().items()},
                "active_parent_evidence_rows": int(cw["parent_evidence"].notna().sum()),
                "disease_bridge_rows": len(dis),
                "identity_status_counts": {str(k): int(v) for k, v in dis["identity_status"].value_counts().items()},
            },
            args.export_json,
        )
        return

    if args.action == "resources":
        _safe_print_json(snapshot_process_tree_memory(), args.export_json)
        return

    # Actions below require AssessmentService + ReasoningCoordinator
    obs_map: dict[str, dict[str, Any]] = {eid: {"presence_status": "PRESENT", "value": None} for eid in args.present}
    for eid in args.absent:
        obs_map[eid] = {"presence_status": "ABSENT", "value": None}
    if not obs_map and args.action != "session-demo":
        obs_map["E_53"] = {"presence_status": "PRESENT", "value": None}

    settings = load_settings()
    svc = AssessmentService(settings)
    try:
        from backend.app.reasoning.reasoning_coordinator import ReasoningCoordinator
        coord = ReasoningCoordinator(svc, cfg=cfg)
        synthetic_payload = {
            "age": args.age,
            "sex": args.sex,
            "chief_complaint": args.chief_complaint,
            "free_texts": [args.chief_complaint],
            "observed_answers": obs_map,
            "pending_proposals": [],
            "pending_clarifications": [],
            "proposal_audit_log": [],
            "question_history": [],
            "questions_asked": 0,
            "max_questions": 15,
            "research_mode": args.mode,
            "license_profile": args.license_profile,
        }

        if args.action == "route":
            ledger = build_ledger_from_session_payload("cli_route", synthetic_payload, revision=1)
            covs = {
                eid: project_ledger_for_engine(ledger, eid, target_license=args.license_profile)["coverage"]
                for eid in coord.capabilities
            }
            decs = route_engines(
                requested_mode=ResearchMode(args.mode),
                session_license=args.license_profile,
                capabilities=coord.capabilities,
                coverages=covs,
                association_cohort=args.cohort,
                explicit_setting=args.explicit_setting,
            )
            _safe_print_json([d.model_dump(mode="json") for d in decs], args.export_json)
            return

        if args.action in ("infer", "questions", "explain"):
            res = coord.orchestrate(
                session_id="cli_preview",
                session_payload=synthetic_payload,
                revision=1,
                research_mode=args.mode,
                license_profile=args.license_profile,
                association_cohort=args.cohort,
                explicit_setting=args.explicit_setting,
                top_k=args.top_k,
            )
            orch = res["orchestration"]
            if args.action == "infer":
                _safe_print_json(orch.model_dump(mode="json"), args.export_json)
            elif args.action == "questions":
                _safe_print_json(
                    {
                        "mode": args.mode,
                        "reason": res["question_coordination"]["reason"],
                        "deduplicated_count": res["question_coordination"]["deduplicated_count"],
                        "next_question": orch.next_question.model_dump(mode="json") if orch.next_question else None,
                        "candidates": [c.model_dump(mode="json") for c in res["question_coordination"]["candidates"][:10]],
                    },
                    args.export_json,
                )
            else:
                _safe_print_json(
                    {
                        "mode": args.mode,
                        "explanations": orch.explanations,
                        "organized_candidates": [c.model_dump(mode="json") for c in orch.organized_candidates[:10]],
                        "cross_engine_analysis": orch.cross_engine_analysis,
                    },
                    args.export_json,
                )
            return

        if args.action == "session-demo":
            s = svc.start_assessment(
                age=args.age,
                sex=args.sex,
                chief_complaint=args.chief_complaint,
                max_questions=5,
                research_mode=args.mode,
                license_profile=args.license_profile,
            )
            sid, tok = s["session_id"], s["session_token"]
            if s.get("next_question"):
                eid = s["next_question"]["evidence_id"]
                svc.submit_answer(sid, tok, eid, "PRESENT")
            r = svc.get_session_reasoning(
                sid,
                tok,
                association_cohort=args.cohort,
                explicit_setting=args.explicit_setting,
                top_k=args.top_k,
            )
            svc.delete_session(sid, tok)
            _safe_print_json(r, args.export_json)
            return
    finally:
        svc.shutdown()


if __name__ == "__main__":
    main()
