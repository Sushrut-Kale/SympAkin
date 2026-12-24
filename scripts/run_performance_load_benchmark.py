"""Phase 11 & 13: Benchmark backend cold/warm startup, P50/P95/P99 latency, throughput, & secret scan."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import psutil
from fastapi.testclient import TestClient

ROOT = Path(r"S:\SympAkin")
BENCH_OUT = ROOT / "benchmarks" / "results"
sys.path.insert(0, str(ROOT))

from backend.app.config.settings import Settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402


SECRET_PATTERNS = [
    ("openai_or_bearer_sk", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("huggingface_token", re.compile(r"hf_[A-Za-z0-9]{20,}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github_pat", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("private_key_pem", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def scan_secrets() -> dict[str, object]:
    findings = []
    scanned_files = 0
    for ext in ("*.py", "*.yaml", "*.yml", "*.toml", "*.json", "*.md", "*.example"):
        for fp in ROOT.rglob(ext):
            s = str(fp)
            if ".venv" in s or ".git" in s or "02_raw" in s or "03_extracted" in s or "cache" in s or "06_quality_reports" in s or "00_source_research" in s:
                continue
            if fp.stat().st_size > 2_000_000:
                continue
            scanned_files += 1
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            for pname, pat in SECRET_PATTERNS:
                if pat.search(txt):
                    findings.append({"file": str(fp.relative_to(ROOT)), "pattern": pname})
    return {"scanned_files": scanned_files, "secret_findings_count": len(findings), "findings": findings}


def main() -> None:
    BENCH_OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        t_cold0 = time.perf_counter()
        settings = Settings(
            env="benchmark",
            dataset_snapshot_version="V2_FROZEN_2026_12_24",
            model_dir=ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3",
            session_db_path=tmp / "perf_sessions.db",
            session_ttl_seconds=3600,
            default_max_questions=10,
            min_eig_threshold=0.015,
            entropy_abstention_threshold=2.8,
            confidence_abstention_threshold=0.25,
            max_body_bytes=65536,
            rate_limit_per_minute=100_000,
            allowed_origins=("http://127.0.0.1:3000",),
            admin_key="bench-key",
        )
        app = create_app(settings_override=settings)
        with TestClient(app) as client:
            cold_start_ms = (time.perf_counter() - t_cold0) * 1000.0

            # Warm health check latency
            t_w0 = time.perf_counter()
            client.get("/health/ready")
            warm_health_ms = (time.perf_counter() - t_w0) * 1000.0

            # Benchmark 50 sequential 5-turn sessions (~250 answer requests + 50 start + 50 diff = 350 requests)
            latencies_ms: list[float] = []
            t_all0 = time.perf_counter()
            for _ in range(50):
                t0 = time.perf_counter()
                s = client.post("/api/v1/assessment/start", json={"age": 35, "sex": "F", "chief_complaint": "fever", "include_kg_context": False}).json()
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                sid, tok = s["session_id"], s["session_token"]
                hdr = {"X-Session-Token": tok}
                q = s["next_question"]
                for step in range(4):
                    if not q:
                        break
                    t1 = time.perf_counter()
                    a = client.post(f"/api/v1/assessment/{sid}/answer", headers=hdr, json={"evidence_id": q["evidence_id"], "presence_status": "ABSENT"}).json()
                    latencies_ms.append((time.perf_counter() - t1) * 1000.0)
                    q = a.get("next_question")
                t2 = time.perf_counter()
                client.get(f"/api/v1/assessment/{sid}/differential", headers=hdr)
                latencies_ms.append((time.perf_counter() - t2) * 1000.0)
            total_s = time.perf_counter() - t_all0

            # Concurrent capacity check: 20 simultaneous starts
            def one_start(_: int) -> int:
                return client.post("/api/v1/assessment/start", json={"age": 45, "sex": "M", "chief_complaint": "cough", "include_kg_context": False}).status_code

            t_conc0 = time.perf_counter()
            with ThreadPoolExecutor(max_workers=8) as ex:
                c_res = list(ex.map(one_start, range(20)))
            conc_ms = (time.perf_counter() - t_conc0) * 1000.0

    arr = np.array(latencies_ms, dtype=np.float64)
    rss_mb = psutil.Process().memory_info().rss / (1024 * 1024)
    sec_scan = scan_secrets()

    perf = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cold_start_ms": round(cold_start_ms, 2),
        "warm_health_ms": round(warm_health_ms, 2),
        "total_requests_measured": int(len(arr)),
        "mean_latency_ms": round(float(np.mean(arr)), 2),
        "p50_latency_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_latency_ms": round(float(np.percentile(arr, 95)), 2),
        "p99_latency_ms": round(float(np.percentile(arr, 99)), 2),
        "throughput_req_per_sec": round(len(arr) / total_s, 2),
        "concurrent_20_starts_ok": c_res.count(200),
        "concurrent_20_starts_ms": round(conc_ms, 2),
        "peak_process_rss_mb": round(rss_mb, 2),
        "secret_scan": sec_scan,
    }
    (BENCH_OUT / "performance_and_security.json").write_text(json.dumps(perf, indent=2), encoding="utf-8")
    print("PERFORMANCE_AND_SECURITY:", json.dumps(perf, indent=2))


if __name__ == "__main__":
    main()
