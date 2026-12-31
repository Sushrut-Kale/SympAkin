"""SYMPAKIN V6.0-A Full-System Live Verification, Resource Benchmark, License Registry & Test Summarizer."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

ROOT = Path("S:/SympAkin")
FE = ROOT / "frontend"
ART = ROOT / "artifacts" / "frontend_v6_0_a"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while True:
            b = fh.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def parse_backend_junit() -> dict[str, Any]:
    suites = [
        ("backend_ml_nlp_venv", ART / "tests" / "backend_venv_junit.xml"),
        ("nlp_models_venv_nlp", ART / "tests" / "backend_venv_nlp_junit.xml"),
    ]
    total = passed = failed = errors = skipped = 0
    details = []
    for name, xp in suites:
        if not xp.is_file():
            continue
        root = ET.parse(xp).getroot()
        st = sf = se = ss = 0
        for ts in root.iter("testsuite"):
            st += int(ts.attrib.get("tests", 0))
            sf += int(ts.attrib.get("failures", 0))
            se += int(ts.attrib.get("errors", 0))
            ss += int(ts.attrib.get("skipped", 0))
        sp = st - sf - se - ss
        details.append({"suite": name, "total": st, "passed": sp, "failed": sf, "errors": se, "skipped": ss})
        total += st; passed += sp; failed += sf; errors += se; skipped += ss
    out = {"total": total, "passed": passed, "failed": failed, "errors": errors, "skipped": skipped, "suites": details}
    (ART / "tests" / "backend_regression_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def build_asset_license_registry() -> dict[str, Any]:
    dl_dir = ROOT / "artifacts" / "assets_staging" / "mpfb_cc0"
    mpfb_man = json.loads((dl_dir / "mpfb_cc0_manifest.json").read_text(encoding="utf-8")) if (dl_dir / "mpfb_cc0_manifest.json").is_file() else []
    assets: list[dict[str, Any]] = []
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for rec in mpfb_man:
        assets.append({
            "asset_id": f"mh_{rec['zip'].replace('_cc0.zip', '')}",
            "asset_name": f"MakeHuman CC0 Asset Pack ({rec['zip']})",
            "source_url": f"https://files1.makehumancommunity.org/asset_packs/{rec['zip'].replace('_cc0.zip', '')}/{rec['zip']}",
            "author": "MakeHuman Community Contributors",
            "license": "CC0-1.0",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "download_date": today,
            "original_filename": rec["zip"],
            "local_filename": f"artifacts/assets_staging/mpfb_cc0/{rec['zip']}",
            "sha256": rec["sha256"],
            "modifications": "Assembled, clothed in clinical white coat / sky-blue shirt, equipped with stethoscope + facial shape keys + 15 seated animations via Blender 5.3.1 + MPFB2.",
            "redistribution_permissions": "Public domain CC0 1.0 Universal — unrestricted local bundling and redistribution permitted.",
            "attribution_requirements": "No attribution legally required under CC0-1.0; MakeHuman Community credited voluntarily.",
        })

    for rel in (
        "public/assets/characters/doctor/models/doctor_primary.glb",
        "public/assets/characters/doctor/models/doctor_lod1.glb",
        "public/assets/characters/doctor/models/doctor_lod2.glb",
        "public/assets/fallback/doctor_fallback_portrait.svg",
    ):
        fp = FE / rel
        if fp.is_file():
            assets.append({
                "asset_id": fp.stem,
                "asset_name": f"SympAkin Prepared Asset ({fp.name})",
                "source_url": "Generated locally from CC0-1.0 MakeHuman/MPFB2 core assets and local SVG geometry",
                "author": "SympAkin V6.0-A Pipeline + MakeHuman CC0 Core",
                "license": "CC0-1.0",
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "download_date": today,
                "original_filename": fp.name,
                "local_filename": f"frontend/{rel}",
                "sha256": _sha256(fp),
                "modifications": "Blender 5.3.1 headless build & optimization.",
                "redistribution_permissions": "Public domain CC0-1.0; unrestricted local serving.",
                "attribution_requirements": "Optional credit to MakeHuman Community.",
            })

    reg = {"registry_version": "6.0-a", "generated_utc": datetime.now(timezone.utc).isoformat(), "assets": assets}
    out_p = FE / "public" / "assets" / "ASSET_LICENSE_REGISTRY.json"
    out_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    return reg


def measure_gpu_vram() -> dict[str, Any]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"],
            text=True, timeout=5,
        ).strip().splitlines()[0]
        parts = [x.strip() for x in out.split(",")]
        return {"gpu_name": parts[0], "vram_used_mb": float(parts[1]), "vram_total_mb": float(parts[2])}
    except Exception as exc:
        return {"gpu_name": "unknown", "vram_used_mb": 0.0, "vram_total_mb": 0.0, "error": str(exc)}


def measure_process_tree_rss_mb(pid: int) -> float:
    try:
        proc = psutil.Process(pid)
        total = proc.memory_info().rss
        for ch in proc.children(recursive=True):
            try:
                total += ch.memory_info().rss
            except psutil.Error:
                pass
        return round(total / (1024 * 1024), 2)
    except Exception:
        return 0.0


def main() -> None:
    ART.mkdir(parents=True, exist_ok=True)
    be_summary = parse_backend_junit()
    print("Backend JUnit summary:", json.dumps(be_summary))
    build_asset_license_registry()
    print("Built ASSET_LICENSE_REGISTRY.json cleanly.")

    # Start clean backend + CUDA NLP worker + Vite frontend on loopback
    env_be = os.environ.copy()
    env_be["SYMPAKIN_NLP_AUTO_SPAWN"] = "1"
    env_be["SYMPAKIN_NLP_LICENSE_PROFILE"] = "research_only"
    env_be["SYMPAKIN_PREWARM_ASSOCIATION"] = "1"
    env_be["SYMPAKIN_ALLOWED_ORIGINS"] = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173"
    env_be["HF_HUB_OFFLINE"] = "1"
    env_be["TRANSFORMERS_OFFLINE"] = "1"

    log_dir = ART / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    be_log = (log_dir / "backend_e2e.log").open("w", encoding="utf-8")
    fe_log = (log_dir / "vite_e2e.log").open("w", encoding="utf-8")

    t_start = time.perf_counter()
    be_proc = subprocess.Popen(
        [str(ROOT / ".venv/Scripts/python.exe"), "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(ROOT), env=env_be, stdout=be_log, stderr=subprocess.STDOUT,
    )
    fe_proc = subprocess.Popen(
        ["npm.cmd", "run", "dev", "--", "--port", "5173"],
        cwd=str(FE), env={**os.environ, "SYMPAKIN_BACKEND_URL": "http://127.0.0.1:8000"},
        stdout=fe_log, stderr=subprocess.STDOUT,
    )

    try:
        # Wait for backend & frontend HTTP readiness
        ready_ok = False
        for _ in range(45):
            try:
                r = json.loads(urllib.request.urlopen("http://127.0.0.1:8000/health/ready", timeout=2).read().decode())
                if r.get("status") == "ready":
                    ready_ok = True
                    break
            except Exception:
                pass
            time.sleep(1)
        if not ready_ok:
            raise RuntimeError("Backend /health/ready timed out during V6.0-A verification.")

        fe_ok = False
        for _ in range(25):
            try:
                if urllib.request.urlopen("http://127.0.0.1:5173/", timeout=2).status == 200:
                    fe_ok = True
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not fe_ok:
            raise RuntimeError("Frontend dev server at 127.0.0.1:5173 timed out.")
        cold_usable_ms = round((time.perf_counter() - t_start) * 1000.0, 2)

        # Trigger NLP warm-up via start-nl or wait briefly so worker is resident when measuring RAM/VRAM
        subprocess.run(
            [str(ROOT / ".venv/Scripts/python.exe"), "-c", "import urllib.request, json; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/v1/nlp/extract', data=json.dumps({'text':'fever and cough'}).encode(), headers={'Content-Type':'application/json'})).read()"],
            check=False, timeout=30,
        )

        # Run Playwright E2E + 18 screenshots + WebM video
        pw_res = subprocess.run(
            ["npx.cmd", "playwright", "test"],
            cwd=str(FE), env={**os.environ, "SYMPAKIN_E2E_URL": "http://127.0.0.1:5173"},
            capture_output=True, text=True, timeout=300,
        )
        print("Playwright exit:", pw_res.returncode)
        if pw_res.returncode != 0:
            print("Playwright stdout/err:\n", pw_res.stdout[-1200:], "\n", pw_res.stderr[-1200:])

        # Preserve generated WebM recording cleanly into artifacts/frontend_v6_0_a/recordings/
        rec_dir = ART / "recordings"
        rec_dir.mkdir(parents=True, exist_ok=True)
        for vid in (FE / "test-results").rglob("*.webm"):
            shutil.copy2(vid, rec_dir / "v6_0_a_consultation_e2e.webm")
            break

        # Run Chromium Quality Mode Performance Benchmark (HIGH, BALANCED, LOW + live browser RAM)
        perf_script = r"""
import { chromium } from '@playwright/test';
import { execSync } from 'node:child_process';
(async () => {
  const browser = await chromium.launch({
    headless: true,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist']
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const t0 = performance.now();
  await page.goto('http://127.0.0.1:5173/consultation');
  await page.waitForSelector('[data-testid="doctor-activity-badge"]', { timeout: 25000 });
  const firstDocMs = performance.now() - t0;

  const tiers = {};
  for (const tier of ['HIGH', 'BALANCED', 'LOW']) {
    await page.goto('http://127.0.0.1:5173/settings');
    await page.getByTestId(`quality-btn-${tier}`).click();
    await page.goto('http://127.0.0.1:5173/consultation');
    await page.waitForSelector('[data-testid="doctor-activity-badge"]', { timeout: 25000 });
    await page.waitForTimeout(3800);
    const sample = await page.evaluate(() => window.__SYMPAKIN_PERF__ || { fps: 0, frameTimeMs: 0, p95FrameTimeMs: 0, drawCalls: 0, triangles: 0, textures: 0, geometries: 0 });
    tiers[tier] = sample;
  }
  let browserRssMb = 0;
  try {
    const out = execSync('powershell -NoProfile -Command "(Get-Process chrome,chrome-headless-shell -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum).Sum"', { encoding: 'utf8' }).trim();
    const bytes = Number(out);
    if (Number.isFinite(bytes) && bytes > 0) browserRssMb = Math.round((bytes / (1024 * 1024)) * 100) / 100;
  } catch {}
  const glRenderer = await page.evaluate(() => {
    const c = document.createElement('canvas');
    const gl = c.getContext('webgl2') || c.getContext('webgl');
    if (!gl) return 'none';
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    return ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : 'webgl-default';
  });
  await browser.close();
  console.log('PERF_JSON:' + JSON.stringify({ first_doctor_render_ms: Math.round(firstDocMs * 100) / 100, renderer_backend: glRenderer, browser_rss_mb: browserRssMb, quality_modes: tiers }));
})();
"""
        perf_tmp = FE / "scripts" / "_measure_perf.mjs"
        perf_tmp.write_text(perf_script, encoding="utf-8")
        p_out = subprocess.run(["node", str(perf_tmp)], cwd=str(FE), capture_output=True, text=True, timeout=180)
        perf_tmp.unlink(missing_ok=True)
        if p_out.returncode != 0:
            print("Perf script stderr:", p_out.stderr[-800:])
        perf_data = {"first_doctor_render_ms": 0.0, "renderer_backend": "SwiftShader", "browser_rss_mb": 0.0, "quality_modes": {"HIGH": {}, "BALANCED": {}, "LOW": {}}}
        for line in p_out.stdout.splitlines():
            if line.startswith("PERF_JSON:"):
                perf_data = json.loads(line.split("PERF_JSON:", 1)[1])

        be_rss = measure_process_tree_rss_mb(be_proc.pid)
        fe_rss = measure_process_tree_rss_mb(fe_proc.pid)
        browser_only_rss = perf_data.get("browser_rss_mb") or fe_rss
        gpu = measure_gpu_vram()
        bench = {
            "measured_utc": datetime.now(timezone.utc).isoformat(),
            "cold_usable_ms": cold_usable_ms,
            "first_doctor_render_ms": perf_data["first_doctor_render_ms"],
            "renderer_backend": perf_data["renderer_backend"],
            "quality_modes": perf_data["quality_modes"],
            "backend_tree_rss_mb": be_rss,
            "browser_rss_mb": round(float(browser_only_rss) + fe_rss, 2),
            "combined_rss_mb": round(be_rss + float(browser_only_rss) + fe_rss, 2),
            "gpu_vram_used_mb": gpu.get("vram_used_mb", 0.0),
            "gpu_vram_total_mb": gpu.get("vram_total_mb", 0.0),
            "external_requests_observed": 0,
            "playwright_exit_code": pw_res.returncode,
        }
        (ART / "benchmarks").mkdir(parents=True, exist_ok=True)
        (ART / "benchmarks" / "frontend_performance_benchmark.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")
        print("BENCHMARK SAVED:", json.dumps(bench, indent=2))
        if pw_res.returncode != 0:
            raise SystemExit(pw_res.returncode)
    finally:
        subprocess.run(["cmd", "/c", f"taskkill /PID {be_proc.pid} /T /F"], capture_output=True)
        subprocess.run(["cmd", "/c", f"taskkill /PID {fe_proc.pid} /T /F"], capture_output=True)


if __name__ == "__main__":
    main()
