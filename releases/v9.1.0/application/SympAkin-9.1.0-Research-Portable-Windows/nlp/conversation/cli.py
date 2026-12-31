"""Offline Terminal Demonstration Using Real V4.1 ConversationEngine & Backend Contracts (Section 46)."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.services.assessment_service import AssessmentService
from nlp.conversation.conversation_engine import ConversationEngine


def run_terminal_session(
    scripted_inputs: list[str] | None = None,
    age: float = 35.0,
    sex: str = "F",
    license_profile: str = "unrestricted",
    use_worker: bool = False,
) -> dict[str, Any]:
    """Run real ConversationEngine session interactively or via scripted commands."""
    tmp_db = Path(tempfile.mkdtemp(prefix="sympakin_cli_")) / "cli_sessions.db"
    cfg = replace(
        load_settings(),
        session_db_path=tmp_db,
        nlp_license_profile=license_profile,
        nlp_auto_spawn_worker=use_worker,
    )
    svc = AssessmentService(cfg)
    eng = ConversationEngine(svc)
    transcript: list[dict[str, Any]] = []

    try:
        start_resp = eng.start_conversation(age=age, sex=sex, max_questions=6)
        sid = start_resp["session_id"]
        tok = start_resp["session_token"]
        rev = start_resp["revision"]
        print(f"\n[Session {sid}] (state={start_resp['dialogue_state']})")
        print(f"Assistant: {start_resp['assistant_message']}\n")
        transcript.append({"role": "assistant", "response": start_resp})

        inputs_iter = iter(scripted_inputs) if scripted_inputs is not None else None
        while True:
            try:
                user_line = next(inputs_iter) if inputs_iter is not None else input("You: ")
            except (StopIteration, EOFError):
                break
            cmd = user_line.strip()
            if not cmd:
                continue
            print(f"You: {cmd}")
            low = cmd.lower()
            if low == "/summary":
                res = eng.get_summary(sid, tok)
                print(f"Summary JSON:\n{json.dumps(res, indent=2)}\n")
                transcript.append({"role": "command_summary", "summary": res})
                continue
            if low == "/pause":
                resp = eng.pause(sid, tok, expected_revision=rev)
            elif low == "/resume":
                resp = eng.resume(sid, tok, expected_revision=rev)
            elif low == "/finish":
                resp = eng.finish(sid, tok, expected_revision=rev)
            elif low == "/delete":
                dres = eng.delete(sid, tok)
                print(f"Deleted: {dres}")
                transcript.append({"role": "command_delete", "result": dres})
                break
            elif low.startswith("/reject "):
                pid = cmd.split(None, 1)[1].strip()
                resp = eng.process_message(
                    sid, tok, f"reject {pid}", expected_revision=rev,
                    proposal_actions=[{"proposal_id": pid, "action": "REJECT"}],
                )
            elif low.startswith("/correct "):
                parts = cmd.split()
                pid, pst = parts[1], parts[2].upper()
                resp = eng.process_message(
                    sid, tok, f"correct {pid} to {pst}", expected_revision=rev,
                    proposal_actions=[{"proposal_id": pid, "action": "CORRECT", "presence_status": pst}],
                )
            else:
                resp = eng.process_message(sid, tok, cmd, expected_revision=rev)

            rev = resp["revision"]
            print(f"Assistant ({resp['dialogue_state']} | confirmed={resp['confirmed_evidence_count']}): {resp['assistant_message']}")
            if resp.get("pending_proposals"):
                for p in resp["pending_proposals"]:
                    print(f"  [Proposal {p['proposal_id']}] {p['evidence_id']}={(p.get('original_span') or {}).get('text')} -> {p['proposed_assertion']}")
            print()
            transcript.append({"role": "turn", "user": cmd, "response": resp})
            if resp["dialogue_state"] in ("ASSESSMENT_COMPLETE", "INSUFFICIENT_INFORMATION", "ESCALATION_REQUIRED", "SESSION_TERMINATED"):
                break

        return {"session_id": sid, "final_state": transcript[-1], "transcript": transcript}
    finally:
        svc.shutdown()


def main() -> int:
    parser = argparse.ArgumentParser(description="SympAkin V4.1 Offline Terminal Conversation Demo")
    parser.add_argument("--age", type=float, default=35.0)
    parser.add_argument("--sex", default="F", choices=["M", "F", "OTHER", "UNKNOWN"])
    parser.add_argument("--profile", default="unrestricted", choices=["unrestricted", "research_only"])
    parser.add_argument("--worker", action="store_true", help="Spawn local CUDA/CPU transformer worker")
    parser.add_argument("--demo", action="store_true", help="Run built-in multi-turn offline demonstration")
    args = parser.parse_args()

    demo_script = [
        "I have a fever without cough, and a severe headache for two days.",
        "confirm all",
        "no",
        "confirm all",
        "/summary",
        "/pause",
        "/resume",
        "/finish",
    ] if args.demo else None
    run_terminal_session(
        scripted_inputs=demo_script,
        age=args.age,
        sex=args.sex,
        license_profile=args.profile,
        use_worker=args.worker,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
