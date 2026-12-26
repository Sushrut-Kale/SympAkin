"""SYMPAKIN V6.0-B Full-System Live E2E Verification, Vulkan vs SwiftShader GPU Benchmark & Artifact Collector."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

ROOT = Path("S:/SympAkin")
FE = ROOT / "frontend"
ART = ROOT / "artifacts" / "frontend_v6_0_b"
DOC = ROOT / "documentation" / "v6_0_b"


def measure_process_tree_rss_mb(root_pid: int) -> float:
    total = 0
    try:
        p = psutil.Process(root_pid)
        procs = [p] + p.children(recursive=True)
        for pr in procs:
            if pr.is_running():
                total += pr.memory_info().rss
    except Exception:
        pass
    return round(total / (1024 * 1024), 2)


def measure_gpu_vram() -> dict[str, Any]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        ).strip()
        if out:
            line = out.splitlines()[0]
            parts = [x.strip() for x in line.split(",")]
            return {"gpu_name": parts[0], "vram_used_mb": float(parts[1]), "vram_total_mb": float(parts[2])}
    except Exception:
        pass
    return {"gpu_name": "Unavailable", "vram_used_mb": 0.0, "vram_total_mb": 0.0}


def main() -> None:
    import sys
    perf_only = "--perf-only" in sys.argv
    ART.mkdir(parents=True, exist_ok=True)
    DOC.mkdir(parents=True, exist_ok=True)
    for sub in ("screenshots", "recordings", "tests", "benchmarks", "logs"):
        (ART / sub).mkdir(parents=True, exist_ok=True)

    # Clear prior test-results so WebM capture belongs unambiguously to this run
    tr_dir = FE / "test-results"
    if not perf_only and tr_dir.exists():
        shutil.rmtree(tr_dir, ignore_errors=True)

    db_tmp = ART / "v6_0_b_e2e_sessions.sqlite3"
    if db_tmp.exists():
        db_tmp.unlink()

    env_be = os.environ.copy()
    env_be["SYMPAKIN_SESSION_DB_PATH"] = str(db_tmp)
    env_be["SYMPAKIN_NLP_AUTO_SPAWN"] = "0" if perf_only else "1"
    env_be["SYMPAKIN_NLP_LICENSE_PROFILE"] = "research_only"
    env_be["SYMPAKIN_PREWARM_ASSOCIATION"] = "0"
    env_be["SYMPAKIN_ALLOWED_ORIGINS"] = "http://127.0.0.1:4173,http://127.0.0.1:5173,http://localhost:4173"
    env_be["HF_HUB_OFFLINE"] = "1"
    env_be["TRANSFORMERS_OFFLINE"] = "1"

    be_log = (ART / "logs" / "backend_e2e.log").open("w", encoding="utf-8")
    fe_log = (ART / "logs" / "vite_preview_e2e.log").open("w", encoding="utf-8")

    be_proc = subprocess.Popen(
        [str(ROOT / ".venv/Scripts/python.exe"), "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(ROOT),
        env=env_be,
        stdout=be_log,
        stderr=subprocess.STDOUT,
    )
    fe_proc = subprocess.Popen(
        ["npm.cmd", "run", "preview", "--", "--port", "4173", "--host", "127.0.0.1"],
        cwd=str(FE),
        env={**os.environ, "SYMPAKIN_BACKEND_URL": "http://127.0.0.1:8000"},
        stdout=fe_log,
        stderr=subprocess.STDOUT,
    )

    try:
        t0 = time.perf_counter()
        ready_ok = False
        for _ in range(160):
            try:
                r = json.loads(urllib.request.urlopen("http://127.0.0.1:8000/health/ready", timeout=2).read().decode())
                if r.get("status") == "ready":
                    ready_ok = True
                    break
            except Exception:
                pass
            time.sleep(1)
        if not ready_ok:
            raise RuntimeError("Backend /health/ready timed out during V6.0-B verification.")

        fe_ok = False
        for _ in range(25):
            try:
                if urllib.request.urlopen("http://127.0.0.1:4173/", timeout=2).status == 200:
                    fe_ok = True
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not fe_ok:
            raise RuntimeError("Vite preview at 127.0.0.1:4173 timed out.")
        cold_usable_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        if not perf_only:
            pw_env = {
                **os.environ,
                "SYMPAKIN_E2E_URL": "http://127.0.0.1:4173",
                "PLAYWRIGHT_JSON_OUTPUT_NAME": str(ART / "tests" / "playwright_results.json"),
            }
            pw_res = subprocess.run(
                ["npx.cmd", "playwright", "test", "e2e/body_map.spec.ts", "--reporter=json"],
                cwd=str(FE),
                env=pw_env,
                capture_output=True,
                text=True,
                timeout=240,
            )
            print("Playwright body_map.spec.ts exit:", pw_res.returncode)
            (ART / "tests" / "playwright_raw_stdout.txt").write_text(pw_res.stdout + "\n" + pw_res.stderr, encoding="utf-8")
            if pw_res.stdout.strip().startswith("{"):
                (ART / "tests" / "playwright_results.json").write_text(pw_res.stdout, encoding="utf-8")

            for vid in tr_dir.rglob("*.webm"):
                shutil.copy2(vid, ART / "recordings" / "v6_0_b_anatomy_e2e.webm")
                break
            pw_exit = pw_res.returncode
        else:
            pw_exit = 0

        # 2. Run Hardware Vulkan RTX 5050 vs SwiftShader Dual GPU Performance Benchmark
        perf_res = subprocess.run(
            ["node", "e2e/perf_v6_0_b.mjs"],
            cwd=str(FE),
            env={**os.environ, "SYMPAKIN_E2E_URL": "http://127.0.0.1:4173"},
            capture_output=True,
            text=True,
            timeout=180,
        )
        print("Perf benchmark exit:", perf_res.returncode)
        if perf_res.returncode != 0:
            print("Perf stderr:", perf_res.stderr[-4000:])

        be_rss = measure_process_tree_rss_mb(be_proc.pid)
        fe_rss = measure_process_tree_rss_mb(fe_proc.pid)
        gpu = measure_gpu_vram()

        summary_bench = {
            "measured_utc": datetime.now(timezone.utc).isoformat(),
            "cold_usable_ms": cold_usable_ms,
            "backend_tree_rss_mb": be_rss,
            "preview_server_rss_mb": fe_rss,
            "gpu_hardware": gpu,
            "playwright_exit": pw_exit,
            "perf_exit": perf_res.returncode,
            "screenshots_count": len(list((ART / "screenshots").glob("*.png"))),
            "recordings": [p.name for p in (ART / "recordings").glob("*.webm")],
        }
        if (DOC / "ANATOMY_PERF_MEASUREMENTS.json").is_file():
            summary_bench["render_benchmarks"] = json.loads((DOC / "ANATOMY_PERF_MEASUREMENTS.json").read_text(encoding="utf-8"))
        (ART / "benchmarks" / "v6_0_b_system_benchmark.json").write_text(json.dumps(summary_bench, indent=2), encoding="utf-8")
        print("V6.0-B LIVE VERIFICATION SUMMARY:", json.dumps({k: v for k, v in summary_bench.items() if k != "render_benchmarks"}, indent=2))
        if pw_exit != 0:
            raise SystemExit(pw_exit)
    finally:
        subprocess.run(["cmd", "/c", f"taskkill /PID {be_proc.pid} /T /F"], capture_output=True)
        subprocess.run(["cmd", "/c", f"taskkill /PID {fe_proc.pid} /T /F"], capture_output=True)
        be_log.close()
        fe_log.close()


if __name__ == "__main__":
    main()
