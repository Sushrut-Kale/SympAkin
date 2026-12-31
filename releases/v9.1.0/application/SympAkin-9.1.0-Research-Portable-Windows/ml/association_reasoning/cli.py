"""Local Research CLI for SYMPAKIN V5.0-B Association Reasoning Engine (Section 50)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.association_reasoning.reasoning_engine import AssociationReasoningEngine


def main() -> None:
    ap = argparse.ArgumentParser(description="SYMPAKIN V5.0-B Offline Association Reasoning Research CLI")
    ap.add_argument("--profile", choices=["unrestricted", "research_only"], default="unrestricted")
    ap.add_argument("--cohort", type=int, choices=[0, 1, 2, 3, 4], default=1)
    ap.add_argument("--action", choices=["status", "inspect-disease", "inspect-symptom", "rank", "explain", "suggest-question", "conflicts"], default="status")
    ap.add_argument("--disease-id", type=str, default=None)
    ap.add_argument("--symptom-id", type=str, default=None)
    ap.add_argument("--present", nargs="*", default=[], help="Canonical symptom IDs confirmed PRESENT")
    ap.add_argument("--absent", nargs="*", default=[], help="Canonical symptom IDs confirmed ABSENT")
    ap.add_argument("--top-k", type=int, default=10)
    ap.add_argument("--export-json", type=str, default=None)
    args = ap.parse_args()

    eng = AssociationReasoningEngine.load_engine(profile=args.profile, cohort=args.cohort)
    ev = [{"canonical_evidence_id": s, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": args.profile} for s in args.present]
    ev.extend({"canonical_evidence_id": s, "evidence_state": "ABSENT", "confirmation_status": "CONFIRMED", "license_profile": args.profile} for s in args.absent)

    if args.action == "status":
        out = eng.get_engine_metadata()
    elif args.action == "inspect-disease":
        did = args.disease_id or eng.bundle.disease_ids[0]
        out = eng.explain_candidate(did, ev)
    elif args.action == "inspect-symptom":
        sid = args.symptom_id or eng.bundle.symptom_ids[0]
        edges = eng.bundle.sym_to_edges.get(sid, [])[:25]
        out = {"symptom_id": sid, "meta": eng.bundle.symptom_meta.get(sid), "sample_edges_count": len(edges), "sample_edges": edges}
    elif args.action == "rank":
        out = eng.rank_candidates(ev, top_k=args.top_k).model_dump()
    elif args.action == "explain":
        did = args.disease_id or eng.bundle.disease_ids[0]
        out = eng.explain_candidate(did, ev)
    elif args.action == "suggest-question":
        out = {"questions": eng.suggest_question(ev, top_n=args.top_k)}
    elif args.action == "conflicts":
        c_edges = [e for e in eng.bundle.dis_to_edges.get(args.disease_id, []) if e.get("has_conflict")] if args.disease_id else []
        out = {"cohort": args.cohort, "conflict_nnz": eng.bundle.manifest["conflict_nnz"], "disease_conflicts": c_edges}
    else:
        out = {}

    txt = json.dumps(out, indent=2, default=str)
    if args.export_json:
        Path(args.export_json).write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
