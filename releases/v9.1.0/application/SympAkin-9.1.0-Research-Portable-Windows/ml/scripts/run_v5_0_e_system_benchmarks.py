"""Stages 23-29 Runner: Child-Process Offline Verification, Perf/Memory, 5-Min Sustained Workload, Faults, 100-Parity & 55 Demos."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v5_0_e.configuration import ensure_v5_0_e_dirs, load_v5_0_e_config, sanitize_json, write_clean_json
from ml.evaluation.v5_0_e.system_benchmarks_evaluator import (
    benchmark_performance_memory_and_concurrency,
    run_55_demonstrations,
    run_fault_injection_and_100_legacy_parity,
    run_sustained_5min_workload,
    verify_child_and_parent_offline,
)


def main() -> None:
    t0 = time.perf_counter()
    cfg = load_v5_0_e_config()
    dirs = ensure_v5_0_e_dirs(cfg)
    bench_dir = dirs["artifacts"] / "benchmarks"
    demo_dir = dirs["artifacts"] / "demonstrations"

    offline = verify_child_and_parent_offline()
    write_clean_json(bench_dir / "offline_verification.json", offline)

    perf = benchmark_performance_memory_and_concurrency()
    write_clean_json(bench_dir / "performance_and_memory.json", perf)

    fault_parity = run_fault_injection_and_100_legacy_parity()
    write_clean_json(bench_dir / "fault_and_legacy_100_parity.json", fault_parity)

    demos = run_55_demonstrations()
    write_clean_json(demo_dir / "executed_55_demonstrations.json", demos)

    sustained = run_sustained_5min_workload(
        duration_seconds=int(cfg["statistical_protocol"].get("sustained_workload_duration_seconds", 300)),
        max_rss_mb=float(cfg["statistical_protocol"].get("sustained_workload_max_rss_mb", 5500.0)),
    )
    write_clean_json(bench_dir / "sustained_5min_reliability.json", sustained)

    print(json.dumps(sanitize_json({
        "status": "OK",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "offline_parent_and_child_ok": offline["zero_external_api_calls"],
        "agg_rss_mb": perf["process_tree_memory"]["aggregate_process_tree_rss_mb"],
        "sustained_sessions": sustained["sessions_cycled"],
        "sustained_errors": sustained["error_count"],
        "legacy_100_max_diff": fault_parity["legacy_parity_100"]["max_differential_prob_abs_diff"],
        "demos_executed": len(demos),
        "defects_detected_stage26": len(fault_parity["defects_detected"]),
    }), indent=2))


if __name__ == "__main__":
    main()
