/* global process, document, window, console */
/**
 * SympAkin V6.0-C Dual Renderer & 300-Second Sustained Mixed Workload Benchmark
 * - Fixes Discrepancy #2 (strictly waits for GLB triangles > 1000 so SwiftShader HIGH never samples pre-load furniture)
 * - Measures Hardware RTX 5050 Vulkan vs Software SwiftShader across HIGH / BALANCED / LOW
 * - Measures combined Browser + Backend + CUDA Worker RSS & Windows WDDM Dedicated GPU VRAM
 * - Executes >=300-second continuous mixed consultation + anatomy navigation + confirmation/correction workload
 */
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_PERF = path.resolve(__dirname, "../../documentation/v6_0_c/GPU_BENCHMARK_RAW.json");
const OUT_WORKLOAD = path.resolve(__dirname, "../../documentation/v6_0_c/SUSTAINED_WORKLOAD_RAW.json");
const BASE_URL = process.env.SYMPAKIN_E2E_URL || "http://127.0.0.1:4173";

function sampleSystemResources() {
  try {
    const pyCode = [
      "import psutil, subprocess, json",
      "be_py = 0.0; wk_py = 0.0; node_mb = 0.0; chr_mb = 0.0",
      "for p in psutil.process_iter(['name', 'memory_info']):",
      "    try:",
      "        nm = (p.info['name'] or '').lower()",
      "        mi = p.info['memory_info']",
      "        if not mi: continue",
      "        mb = mi.rss / 1048576.0",
      "        if 'python' in nm:",
      "            cl = ' '.join(p.cmdline() or []).lower()",
      "            if 'nlp_worker_server' in cl: wk_py += mb",
      "            elif 'uvicorn' in cl: be_py += mb",
      "        elif 'node' in nm: node_mb += mb",
      "        elif 'chrome' in nm: chr_mb += mb",
      "    except Exception: pass",
      "cuda_mb = 0.0; gpu_used_mb = 0.0",
      "try:",
      "    nv = subprocess.check_output(['nvidia-smi', '--query-compute-apps=used_memory', '--format=csv,noheader,nounits'], timeout=4).decode()",
      "    cuda_mb = sum(float(x.strip()) for x in nv.splitlines() if x.strip() and x.strip()[0].isdigit())",
      "except Exception: pass",
      "try:",
      "    g = subprocess.check_output(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], timeout=4).decode().strip().splitlines()",
      "    if g and g[0].strip()[0].isdigit(): gpu_used_mb = float(g[0].strip())",
      "except Exception: pass",
      "print(json.dumps({'backend_rss_mb': round(be_py,2), 'nlp_worker_rss_mb': round(wk_py,2), 'node_rss_mb': round(node_mb,2), 'browser_rss_mb': round(chr_mb,2), 'combined_stack_rss_mb': round(be_py+wk_py+chr_mb+node_mb,2), 'cuda_vram_mb': round(cuda_mb,2), 'gpu_total_used_mb': round(gpu_used_mb,2)}))"
    ].join("\n");
    const out = execFileSync("S:\\SympAkin\\.venv\\Scripts\\python.exe", ["-c", pyCode], {
      encoding: "utf-8",
      timeout: 15000,
    }).trim();
    return JSON.parse(out);
  } catch (err) {
    return { error: String(err) };
  }
}

async function measureMode(modeName, launchArgs) {
  const browser = await chromium.launch({ headless: true, args: launchArgs });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on("pageerror", (e) => console.error("PAGEERROR:", e.stack || e.message));

  await page.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("http://127.0.0.1") || u.startsWith("http://localhost") || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    return route.abort();
  });

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  const glInfo = await page.evaluate(() => {
    const c = document.createElement("canvas");
    const gl = c.getContext("webgl2") || c.getContext("webgl");
    if (!gl) return { renderer: "NONE", vendor: "NONE", webgl: false };
    const dbg = gl.getExtension("WEBGL_debug_renderer_info");
    return {
      webgl: true,
      vendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
      renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    };
  });

  async function setQualityViaSpa(tier) {
    await page.locator('nav a[href="/settings"]').first().click();
    await page.getByTestId(`quality-btn-${tier}`).click();
    await page.waitForTimeout(250);
  }

  await page.getByTestId("start-consultation-btn").click();
  await page.waitForURL(/\/consultation\/sess_/);

  const results = {};
  for (const tier of ["HIGH", "BALANCED", "LOW"]) {
    await setQualityViaSpa(tier);
    await page.locator('nav a[href*="/consultation"]').first().click();
    // STRICT Discrepancy #2 Fix: Wait for Doctor GLB + room triangles > 15000 (not furniture-only 468!)
    await page.evaluate(() => { window.__SYMPAKIN_PERF__ = null; });
    await page.waitForFunction(
      () => Boolean(window.__SYMPAKIN_PERF__ && window.__SYMPAKIN_PERF__.triangles > 15000),
      null,
      { timeout: 45_000 },
    );
    await page.waitForTimeout(1600);
    const doctorOnly = await page.evaluate(() => window.__SYMPAKIN_PERF__);

    // Combined Doctor + Inline Body Map
    const inlineBtn = page.getByTestId("toggle-inline-bodymap-btn");
    await page.evaluate(() => { window.__SYMPAKIN_ANATOMY_PERF__ = null; });
    if ((await inlineBtn.innerText()).includes("Inline Body Map")) {
      await inlineBtn.click();
    }
    await page.waitForFunction(
      () => Boolean(window.__SYMPAKIN_ANATOMY_PERF__ && window.__SYMPAKIN_ANATOMY_PERF__.triangles > 2000),
      null,
      { timeout: 45_000 },
    );
    await page.waitForTimeout(1400);
    const combinedDoctor = await page.evaluate(() => window.__SYMPAKIN_PERF__);
    const combinedAnatomy = await page.evaluate(() => window.__SYMPAKIN_ANATOMY_PERF__);
    const combined = {
      doctor_fps: combinedDoctor?.fps ?? 0,
      anatomy_fps: combinedAnatomy?.fps ?? 0,
      fps: Math.min(combinedDoctor?.fps ?? 60, combinedAnatomy?.fps ?? 60),
      triangles: (combinedDoctor?.triangles ?? 0) + (combinedAnatomy?.triangles ?? 0),
      calls: (combinedDoctor?.calls ?? 0) + (combinedAnatomy?.calls ?? 0),
      geometries: (combinedDoctor?.geometries ?? 0) + (combinedAnatomy?.geometries ?? 0),
      tier,
    };
    if ((await inlineBtn.innerText()).includes("Hide Inline")) {
      await inlineBtn.click();
      await page.waitForTimeout(300);
    }

    // Standalone Anatomy Surface
    await page.evaluate(() => { window.__SYMPAKIN_ANATOMY_PERF__ = null; });
    await page.getByTestId("open-full-bodymap-link").click();
    await page.waitForURL(/\/body-map/);
    await page.waitForFunction(
      () => Boolean(window.__SYMPAKIN_ANATOMY_PERF__ && window.__SYMPAKIN_ANATOMY_PERF__.triangles > 2000),
      null,
      { timeout: 45_000 },
    );
    await page.waitForTimeout(1200);
    const anatomySurface = await page.evaluate(() => window.__SYMPAKIN_ANATOMY_PERF__);

    let anatomySkeletal = null;
    if (tier === "HIGH") {
      await page.evaluate(() => { window.__SYMPAKIN_ANATOMY_PERF__ = null; });
      await page.getByTestId("layer-toggle-skeletal").click();
      await page.waitForFunction(
        () => Boolean(window.__SYMPAKIN_ANATOMY_PERF__ && window.__SYMPAKIN_ANATOMY_PERF__.triangles > 100000),
        null,
        { timeout: 45_000 },
      );
      await page.waitForTimeout(1200);
      anatomySkeletal = await page.evaluate(() => window.__SYMPAKIN_ANATOMY_PERF__);
      await page.getByTestId("layer-toggle-skeletal").click();
    }

    results[tier] = {
      doctor_only: doctorOnly,
      anatomy_surface_only: anatomySurface,
      anatomy_combined_with_doctor: combined,
      ...(anatomySkeletal ? { anatomy_surface_plus_skeletal: anatomySkeletal } : {}),
    };
  }

  const memAtEnd = sampleSystemResources();
  await browser.close();
  return { mode: modeName, gl: glInfo, tiers: results, system_resources: memAtEnd };
}

async function runSustainedWorkload300s() {
  const durationTargetSec = Number(process.env.SYMPAKIN_WORKLOAD_SEC || "305");
  const browser = await chromium.launch({
    headless: true,
    args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-webgl", "--ignore-gpu-blocklist"],
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const pageErrors = [];
  const consoleErrors = [];
  page.on("pageerror", (e) => pageErrors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });

  await page.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("http://127.0.0.1") || u.startsWith("http://localhost") || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    return route.abort();
  });

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  const samples = [];
  const t0 = Date.now();
  let cycle = 0;

  while ((Date.now() - t0) / 1000 < durationTargetSec) {
    cycle += 1;
    // Start or reset cleanly per 3 cycles to exercise full lifecycle without artificial waits
    if (cycle === 1 || /\/$/.test(page.url())) {
      await page.getByTestId("start-consultation-btn").click();
      await page.waitForURL(/\/consultation\/sess_/, { waitUntil: "commit", timeout: 25_000 });
    }

    await page.getByTestId("symptom-nl-input").fill("I have mild headache and cough");
    await page.getByTestId("send-symptom-btn").click();
    await page.waitForTimeout(800);

    const confAll = page.getByTestId("confirm-all-proposals-btn");
    const singleConf = page.locator('[data-testid^="confirm-btn-"]').first();
    if (await confAll.isVisible().catch(() => false)) {
      await confAll.click();
    } else if (await singleConf.isVisible().catch(() => false)) {
      await singleConf.click();
    }
    await page.waitForTimeout(700);

    // Navigate Consultation <-> Body Map <-> Summary <-> Consultation
    await page.getByTestId("open-full-bodymap-link").click();
    await page.waitForURL(/\/body-map/);
    await page.waitForTimeout(1000);
    const skeletal = page.getByTestId("layer-toggle-skeletal");
    if (await skeletal.isVisible().catch(() => false)) {
      await skeletal.click();
      await page.waitForTimeout(600);
      await skeletal.click();
    }

    await page.locator('nav a[href*="/consultation"]').first().click();
    await page.waitForURL(/\/consultation/);
    await page.waitForTimeout(900);

    const doctorPerf = await page.evaluate(() => window.__SYMPAKIN_PERF__ || null);
    const sysRes = sampleSystemResources();
    samples.push({
      cycle,
      elapsed_sec: Math.round((Date.now() - t0) / 1000),
      doctor_perf: doctorPerf,
      ...sysRes,
    });

    if (cycle % 3 === 0) {
      await page.getByRole("link", { name: /Assessment Summary/i }).click();
      await page.waitForTimeout(500);
      await page.getByTestId("delete-session-btn").click();
      await page.waitForURL(/\/$/, { waitUntil: "commit", timeout: 25_000 });
      await page.waitForTimeout(400);
    }
  }

  await browser.close();
  const elapsedSec = Math.round((Date.now() - t0) / 1000);
  const res = {
    started_utc: new Date(t0).toISOString(),
    completed_utc: new Date().toISOString(),
    elapsed_seconds: elapsedSec,
    cycles_completed: cycle,
    unexpected_page_errors: pageErrors,
    unexpected_console_errors: consoleErrors,
    samples,
  };
  fs.mkdirSync(path.dirname(OUT_WORKLOAD), { recursive: true });
  fs.writeFileSync(OUT_WORKLOAD, JSON.stringify(res, null, 2));
  console.log(`SAVED SUSTAINED WORKLOAD (${elapsedSec}s, ${cycle} cycles, errors=${pageErrors.length}):`, OUT_WORKLOAD);
}

(async () => {
  const skipPerf = process.env.SYMPAKIN_SKIP_DUAL_PERF === "1";
  const skipWorkload = process.env.SYMPAKIN_SKIP_WORKLOAD === "1";
  if (!skipPerf) {
    const vulkan = await measureMode("HARDWARE_RTX_5050_VULKAN", [
      "--use-gl=angle",
      "--use-angle=vulkan",
      "--enable-webgl",
      "--ignore-gpu-blocklist",
    ]);
    const swiftshader = await measureMode("SOFTWARE_SWIFTSHADER", [
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-webgl",
      "--ignore-gpu-blocklist",
    ]);
    const out = { generated_at: new Date().toISOString(), benchmarks: [vulkan, swiftshader] };
    fs.mkdirSync(path.dirname(OUT_PERF), { recursive: true });
    fs.writeFileSync(OUT_PERF, JSON.stringify(out, null, 2));
    console.log("SAVED V6.0-C PERF REPORT:", OUT_PERF);
  }
  if (!skipWorkload) {
    await runSustainedWorkload300s();
  }
})();
