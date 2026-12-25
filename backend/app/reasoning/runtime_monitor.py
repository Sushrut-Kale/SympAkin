"""Runtime Process-Tree Resource & Latency Monitoring (Sections 46, 47)."""

from __future__ import annotations

from typing import Any

import psutil


def snapshot_process_tree_memory() -> dict[str, Any]:
    """Measure current backend process + all active child subprocesses (e.g., PyTorch NLP worker)."""
    proc = psutil.Process()
    main_rss_mb = round(proc.memory_info().rss / 1048576.0, 2)
    children_info: list[dict[str, Any]] = []
    agg_rss = proc.memory_info().rss
    for ch in proc.children(recursive=True):
        try:
            crss = ch.memory_info().rss
            agg_rss += crss
            children_info.append({"pid": ch.pid, "name": ch.name(), "rss_mb": round(crss / 1048576.0, 2)})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    vm = psutil.virtual_memory()
    return {
        "main_pid": proc.pid,
        "main_rss_mb": main_rss_mb,
        "child_processes": children_info,
        "aggregate_process_tree_rss_mb": round(agg_rss / 1048576.0, 2),
        "system_ram_total_gb": round(vm.total / 1073741824.0, 2),
        "system_ram_available_gb": round(vm.available / 1073741824.0, 2),
        "cpu_logical_cores": psutil.cpu_count(logical=True),
    }
