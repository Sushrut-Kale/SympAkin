"""Execute Complete V5.0-E-R Security, Timeout, Conversation, Evidence, Association & System Qualification Benchmarks."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v5_0_e_r.association_bridge_adapter import evaluate_association_bridge_paths
from ml.evaluation.v5_0_e_r.conversation_and_evidence_eval import (
    evaluate_conversation_320_and_220_new,
    evaluate_oracle_5way_and_10_incidents,
    evaluate_safety_11_contexts_and_open_set_10,
)
from ml.evaluation.v5_0_e_r.preflight_and_reproduction import ensure_v5_0_e_r_dirs
from ml.evaluation.v5_0_e_r.security_and_timeout_eval import (
    run_confirmation_security_matrix_55,
    run_timeout_100_and_stress_benchmark,
)
from ml.evaluation.v5_0_e_r.system_and_qualification_eval import (
    benchmark_concurrency_perf_and_resources,
    run_db_crash_recovery_parity_and_30_demos,
    run_sustained_mixed_workload,
    verify_offline_parent_and_child,
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-step", type=int, default=1)
    args = ap.parse_args()
    t0 = time.perf_counter()
    dirs = ensure_v5_0_e_r_dirs()
    art = dirs["artifacts"]

    if args.from_step <= 1:
        print("[1/10] running sec55...", flush=True)
        sec55 = run_confirmation_security_matrix_55()
        (art / "security" / "confirmation_security_matrix_55.json").write_text(json.dumps(sec55, indent=2), encoding="utf-8")
    else:
        sec55 = json.loads((art / "security" / "confirmation_security_matrix_55.json").read_text(encoding="utf-8"))

    if args.from_step <= 2:
        print("[2/10] running timeout100...", flush=True)
        to100 = run_timeout_100_and_stress_benchmark(n_repeats=100)
        (art / "timeout_tests" / "timeout_100_and_stress.json").write_text(json.dumps(to100, indent=2), encoding="utf-8")
    else:
        to100 = json.loads((art / "timeout_tests" / "timeout_100_and_stress.json").read_text(encoding="utf-8"))

    if args.from_step <= 3:
        print("[3/10] running association bridge eval...", flush=True)
        bridge_eval = evaluate_association_bridge_paths(n_patients=200)
        (art / "association_bridge" / "association_bridge_evaluation.json").write_text(json.dumps(bridge_eval, indent=2), encoding="utf-8")
    else:
        bridge_eval = json.loads((art / "association_bridge" / "association_bridge_evaluation.json").read_text(encoding="utf-8"))

    if args.from_step <= 4:
        print("[4/10] running conv 320+220...", flush=True)
        conv_eval = evaluate_conversation_320_and_220_new()
        (art / "conversation" / "conversation_320_plus_220.json").write_text(json.dumps(conv_eval, indent=2), encoding="utf-8")
    else:
        conv_eval = json.loads((art / "conversation" / "conversation_320_plus_220.json").read_text(encoding="utf-8"))

    if args.from_step <= 5:
        print("[5/10] running 5-way oracle & evidence reliability...", flush=True)
        ev_rel = evaluate_oracle_5way_and_10_incidents()
        (art / "evidence_reliability" / "oracle_5way_and_mapper.json").write_text(json.dumps(ev_rel, indent=2), encoding="utf-8")
    else:
        ev_rel = json.loads((art / "evidence_reliability" / "oracle_5way_and_mapper.json").read_text(encoding="utf-8"))

    if args.from_step <= 6:
        print("[6/10] running safety 11 & open-set 10...", flush=True)
        saf_os = evaluate_safety_11_contexts_and_open_set_10()
        (art / "qualification" / "safety_11_and_open_set_10.json").write_text(json.dumps(saf_os, indent=2), encoding="utf-8")
    else:
        saf_os = json.loads((art / "qualification" / "safety_11_and_open_set_10.json").read_text(encoding="utf-8"))

    if args.from_step <= 7:
        print("[7/10] running offline parent & child...", flush=True)
        off = verify_offline_parent_and_child()
        (art / "offline" / "offline_verification.json").write_text(json.dumps(off, indent=2), encoding="utf-8")
    else:
        off = json.loads((art / "offline" / "offline_verification.json").read_text(encoding="utf-8"))

    if args.from_step <= 8:
        print("[8/10] running perf, concurrency 1..50 & GPU/RSS...", flush=True)
        perf = benchmark_concurrency_perf_and_resources()
        (art / "performance" / "perf_concurrency_memory.json").write_text(json.dumps(perf, indent=2), encoding="utf-8")
    else:
        perf = json.loads((art / "performance" / "perf_concurrency_memory.json").read_text(encoding="utf-8"))

    if args.from_step <= 9:
        print("[9/10] running crash recovery, parity 100 & 30 demos...", flush=True)
        sys_rec = run_db_crash_recovery_parity_and_30_demos()
        (art / "demonstrations" / "crash_parity100_demos30.json").write_text(json.dumps(sys_rec, indent=2), encoding="utf-8")
    else:
        sys_rec = json.loads((art / "demonstrations" / "crash_parity100_demos30.json").read_text(encoding="utf-8"))

    print("[10/10] running sustained 300s workload...", flush=True)
    sust = run_sustained_mixed_workload(duration_seconds=300, max_rss_mb=5500.0)
    (art / "performance" / "sustained_300s_reliability.json").write_text(json.dumps(sust, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": "OK",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "sec_55_passed": f"{sec55['passed_cases']}/{sec55['total_cases']}",
        "sec_unauth_mutations": sec55["unauthorized_evidence_mutations"],
        "timeout_p95_ms": to100["p95_caller_latency_ms"],
        "timeout_late_mutations": to100["late_state_mutations"],
        "conv_320_loops": conv_eval["exposed_regression_320"]["unbounded_loops"],
        "conv_320_rep": conv_eval["exposed_regression_320"]["unintended_immediate_repetitions"],
        "conv_220_loops": conv_eval["new_dev_220"]["unbounded_loops"],
        "conv_220_rep": conv_eval["new_dev_220"]["unintended_immediate_repetitions"],
        "offline_ok": off["zero_external_api_calls"],
        "sust_300s_sessions": sust["sessions_cycled"],
        "sust_300s_errors": sust["unexpected_errors"],
        "legacy_100_max_diff": sys_rec["legacy_parity_100"]["max_prob_abs_diff"],
        "demos_count": len(sys_rec["demonstrations_30"]),
    }, indent=2))


if __name__ == "__main__":
    main()
