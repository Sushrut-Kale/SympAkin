/* global process, window, document, console, URL, performance, fetch */
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_PERF = path.resolve(__dirname, "../../documentation/v7_0_a/V7_0_A_GPU_RESOURCE_RAW.json");
const OUT_WORKLOAD = path.resolve(__dirname, "../../documentation/v7_0_a/V7_0_A_SUSTAINED_WORKLOAD_RAW.json");
const SYNTH_MED_WAV = path.resolve(__dirname, "../../artifacts/voice_v7_0_a/evaluation/synthetic_medical/MED_023.wav");
const BASE_URL = process.env.SYMPAKIN_E2E_URL || "http://127.0.0.1:4173";

function sampleAllProcesses() {
  try {
    const pyCode = [
      "import psutil, subprocess, json",
      "be_py=0.0; nlp_py=0.0; voice_py=0.0; node_mb=0.0; chr_mb=0.0",
      "for p in psutil.process_iter(['name','memory_info']):",
      "    try:",
      "        nm=(p.info['name'] or '').lower()",
      "        mi=p.info['memory_info']",
      "        if not mi: continue",
      "        mb=mi.rss/1048576.0",
      "        if 'python' in nm:",
      "            cl=' '.join(p.cmdline() or []).lower()",
      "            if 'nlp_worker_server' in cl: nlp_py+=mb",
      "            elif 'voice_worker_server' in cl: voice_py+=mb",
      "            elif 'uvicorn' in cl: be_py+=mb",
      "        elif 'node' in nm: node_mb+=mb",
      "        elif 'chrome' in nm: chr_mb+=mb",
      "    except Exception: pass",
      "vram_mb=0.0",
      "try:",
      "    g=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],timeout=4).decode().strip().splitlines()",
      "    if g and g[0].strip()[0].isdigit(): vram_mb=float(g[0].strip())",
      "except Exception: pass",
      "print(json.dumps({'backend_rss_mb':round(be_py,2),'nlp_worker_rss_mb':round(nlp_py,2),'voice_worker_rss_mb':round(voice_py,2),'node_rss_mb':round(node_mb,2),'browser_rss_mb':round(chr_mb,2),'combined_stack_rss_mb':round(be_py+nlp_py+voice_py+node_mb+chr_mb,2),'gpu_vram_used_mb':round(vram_mb,2)}))",
    ].join("\n");
    const out = execFileSync("S:\\SympAkin\\.venv\\Scripts\\python.exe", ["-c", pyCode], { encoding: "utf-8", timeout: 15000 }).trim();
    return JSON.parse(out);
  } catch (err) {
    return { error: String(err) };
  }
}

async function runHardwareBenchmark() {
  const browser = await chromium.launch({
    headless: true,
    args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-webgl", "--ignore-gpu-blocklist"],
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  await page.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("http://127.0.0.1") || u.startsWith("http://localhost") || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    return route.abort();
  });

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  const gl = await page.evaluate(() => {
    const c = document.createElement("canvas");
    const g = c.getContext("webgl2") || c.getContext("webgl");
    if (!g) return { webgl: false };
    const dbg = g.getExtension("WEBGL_debug_renderer_info");
    return {
      webgl: true,
      vendor: dbg ? g.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : g.getParameter(g.VENDOR),
      renderer: dbg ? g.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : g.getParameter(g.RENDERER),
    };
  });

  await page.getByTestId("start-consultation-btn").click();
  await page.waitForURL(/\/consultation\/sess_/);

  const tiers = {};
  for (const tier of ["HIGH", "BALANCED", "LOW"]) {
    await page.locator('nav a[href="/settings"]').first().click();
    await page.getByTestId(`quality-btn-${tier}`).click();
    await page.locator('nav a[href*="/consultation"]').first().click();
    await page.waitForFunction(
      () => ((window).__SYMPAKIN_PERF__?.triangles ?? 0) > 25000,
      null,
      { timeout: 45_000 },
    );
    await page.waitForTimeout(2400); // Allow governor.reset() clean steady-state window (Discrepancy #1 fix)
    const doctorOnly = await page.evaluate(() => window.__SYMPAKIN_PERF__);

    const inlineBtn = page.getByTestId("toggle-inline-bodymap-btn");
    await inlineBtn.click();
    await page.waitForFunction(
      () => ((window).__SYMPAKIN_ANATOMY_PERF__?.triangles ?? 0) > 2000,
      null,
      { timeout: 45_000 },
    );
    await page.waitForTimeout(1600);
    const combDoc = await page.evaluate(() => window.__SYMPAKIN_PERF__);
    const combAnat = await page.evaluate(() => window.__SYMPAKIN_ANATOMY_PERF__);
    await inlineBtn.click();

    tiers[tier] = {
      doctor_only: doctorOnly,
      combined: {
        fps: Math.min(combDoc?.fps ?? 60, combAnat?.fps ?? 60),
        doctor_fps: combDoc?.fps ?? 0,
        anatomy_fps: combAnat?.fps ?? 0,
        triangles: (combDoc?.triangles ?? 0) + (combAnat?.triangles ?? 0),
      },
    };
  }
  const sysRes = sampleAllProcesses();
  await browser.close();
  fs.mkdirSync(path.dirname(OUT_PERF), { recursive: true });
  fs.writeFileSync(OUT_PERF, JSON.stringify({ generated_utc: new Date().toISOString(), gl, tiers, system_resources: sysRes }, null, 2));
  console.log("SAVED V7_0_A GPU PERF:", OUT_PERF);
}

async function runSustainedVoiceWorkload300s() {
  const wavB64 = fs.readFileSync(SYNTH_MED_WAV).toString("base64");
  const targetSec = Number(process.env.SYMPAKIN_WORKLOAD_SEC || "305");

  const browser = await chromium.launch({
    headless: true,
    args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-webgl", "--ignore-gpu-blocklist"],
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const pageErrors = [];
  const consoleErrors = [];
  const httpErrors = [];
  let activeSessionToken = "";
  page.on("pageerror", (e) => pageErrors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
  page.on("response", async (resp) => {
    if (resp.status() >= 400) {
      httpErrors.push({ url: resp.url(), status: resp.status(), cycle: 0 });
    }
    if (resp.url().includes("/api/v1/conversation/start") && resp.status() === 200) {
      try {
        const j = await resp.json();
        if (j?.session_token) activeSessionToken = String(j.session_token);
      } catch {
        // ignore
      }
    }
  });

  await page.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("http://127.0.0.1") || u.startsWith("http://localhost") || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    return route.abort();
  });

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  await page.getByTestId("reception-backend-ready").waitFor({ state: "visible", timeout: 30_000 });
  const t0 = Date.now();
  const samples = [];
  let cycle = 0;

  while ((Date.now() - t0) / 1000 < targetSec) {
    cycle += 1;
    if (cycle === 1 || /\/$/.test(page.url())) {
      await page.getByTestId("start-consultation-btn").click();
      await page.waitForFunction(() => /\/consultation\/sess_/.test(window.location.pathname), null, { timeout: 25_000 });
    }

    // Exercise real authenticated /voice/transcribe, /voice/synthesize & /voice/status over loopback
    const sessPath = new URL(page.url()).pathname.split("/").pop() || "";
    const turnStats = await page.evaluate(
      async ({ sid, b64, tok }) => {
        if (!tok) {
          return { skipped: true };
        }
        const tAsr0 = performance.now();
        const rAsr = await fetch("/api/v1/voice/transcribe", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Session-Token": tok },
          body: JSON.stringify({ session_id: sid, audio_base64: b64, content_type: "audio/wav", language: "en" }),
        });
        const jAsr = await rAsr.json();
        const asrWall = performance.now() - tAsr0;

        const tTts0 = performance.now();
        const rTts = await fetch("/api/v1/voice/synthesize", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Session-Token": tok },
          body: JSON.stringify({ session_id: sid, text: "Please confirm your dry cough observation.", speed: 1.0 }),
        });
        const jTts = await rTts.json();
        const ttsWall = performance.now() - tTts0;

        const rVs = await fetch("/api/v1/voice/status");
        const jVs = await rVs.json();
        return {
          skipped: false,
          asr_status: rAsr.status,
          asr_wall_ms: Math.round(asrWall * 10) / 10,
          asr_model_ms: jAsr.latency_ms ?? 0,
          tts_status: rTts.status,
          tts_wall_ms: Math.round(ttsWall * 10) / 10,
          tts_model_ms: jTts.latency_ms ?? 0,
          queue_active: jVs.active_requests ?? 0,
        };
      },
      { sid: sessPath, b64: wavB64, tok: activeSessionToken },
    );

    // Also drive UI NLP + Body Map navigation every cycle
    await page.getByTestId("symptom-nl-input").fill("dry cough and mild fever");
    await page.getByTestId("send-symptom-btn").click();
    await page.waitForTimeout(700);
    const confAll = page.getByTestId("confirm-all-proposals-btn");
    if (await confAll.isVisible().catch(() => false)) {
      await confAll.click();
      await page.waitForTimeout(500);
    } else {
      const confFirst = page.locator('[data-testid^="confirm-btn-"]').first();
      if (await confFirst.isVisible().catch(() => false)) {
        await confFirst.click();
        await page.waitForTimeout(500);
      }
    }

    await page.getByTestId("open-full-bodymap-link").click();
    await page.waitForURL(/\/body-map/);
    await page.waitForTimeout(800);
    await page.locator('nav a[href*="/consultation"]').first().click();
    await page.waitForURL(/\/consultation/);
    await page.waitForTimeout(800);

    const docPerf = await page.evaluate(() => window.__SYMPAKIN_PERF__ || null);
    const resMem = sampleAllProcesses();
    samples.push({
      cycle,
      elapsed_sec: Math.round((Date.now() - t0) / 1000),
      turn_stats: turnStats,
      doctor_perf: docPerf,
      ...resMem,
    });

    if (cycle % 3 === 0) {
      await page.getByRole("link", { name: /Assessment Summary/i }).click();
      await page.waitForTimeout(400);
      await page.getByTestId("delete-session-btn").click();
      await page.waitForFunction(() => window.location.pathname === "/", null, { timeout: 25_000 });
      await page.getByTestId("reception-backend-ready").waitFor({ state: "visible", timeout: 15_000 });
      await page.waitForTimeout(300);
    }
  }

  await browser.close();
  const elapsedSec = Math.round((Date.now() - t0) / 1000);
  fs.mkdirSync(path.dirname(OUT_WORKLOAD), { recursive: true });
  fs.writeFileSync(
    OUT_WORKLOAD,
    JSON.stringify({
      started_utc: new Date(t0).toISOString(),
      completed_utc: new Date().toISOString(),
      elapsed_seconds: elapsedSec,
      cycles_completed: cycle,
      unexpected_page_errors: pageErrors,
      unexpected_console_errors: consoleErrors,
      http_errors: httpErrors,
      samples,
    }, null, 2),
  );
  console.log(`SAVED V7_0_A WORKLOAD (${elapsedSec}s, ${cycle} cycles, errors=${pageErrors.length}):`, OUT_WORKLOAD);
}

(async () => {
  await runHardwareBenchmark();
  await runSustainedVoiceWorkload300s();
})();
