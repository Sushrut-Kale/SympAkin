"""Offline CLI Interface for SympAkin V4.0-B Medical NLP Engine (Zero External Calls)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[1])).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.integration.backend_adapter import BackendNLPAdapter  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SympAkin V4.0-B Local Offline Medical NLP CLI")
    parser.add_argument("--text", type=str, help="Single patient utterance to analyze.")
    parser.add_argument("--batch-jsonl", type=Path, help="Input JSONL file containing {'text': ...} lines.")
    parser.add_argument("--question-id", type=str, help="Optional active DDXPlus evidence_id context (e.g., E_91).")
    parser.add_argument("--json", action="store_true", help="Emit full machine-readable JSON output.")
    parser.add_argument("--preview-backend", action="store_true", help="Include validated backend evidence commit preview.")
    args = parser.parse_args(argv)

    adapter = BackendNLPAdapter()
    active_q = None
    if args.question_id and args.question_id in adapter.pipeline.index.ddxplus_evidence_questions:
        qmeta = adapter.pipeline.index.ddxplus_evidence_questions[args.question_id]
        active_q = {"evidence_id": args.question_id, **qmeta}

    if args.text is not None:
        res = adapter.preview_extraction(args.text, active_question=active_q)
        if args.json or args.preview_backend:
            print(json.dumps(res if args.preview_backend else res["nlp_output"], indent=2, ensure_ascii=False))
        else:
            out = res["nlp_output"]
            print(f"[Pipeline {out['pipeline_version']} | lang={out['language']} | {out['latency_ms']} ms]")
            for obs in out["observations"]:
                print(
                    f"  - [{obs['entity_type']}] '{obs['original_text']}' ({obs['start']}:{obs['end']}) "
                    f"-> {obs['canonical_name']} ({obs['canonical_id']}) | {obs['assertion']} | "
                    f"{obs['temporality']} | {obs['experiencer']} | status={obs['mapping_status']} "
                    f"eid={obs['backend_evidence_id']} attrs={obs['attributes']}"
                )
            for c in out["clarifications"]:
                print(f"  ? CLARIFICATION [{c['reason']}]: {c['prompt']}")
            print(f"  * Safety Bridge: escalation={out['safety_bridge'].get('escalation_required')} status={out['safety_bridge'].get('status')}")
        return 0

    if args.batch_jsonl is not None:
        with args.batch_jsonl.open("r", encoding="utf-8") as f:
            for ln in f:
                if not ln.strip():
                    continue
                obj = json.loads(ln)
                res = adapter.preview_extraction(obj["text"], active_question=active_q)
                print(json.dumps(res["nlp_output"], ensure_ascii=False))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
