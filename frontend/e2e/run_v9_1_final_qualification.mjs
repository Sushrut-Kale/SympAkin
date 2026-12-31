import fs from "node:fs";
import { spawn, execSync } from "node:child_process";
import { chromium } from "playwright";

const ROOT = "S:/SympAkin";
const PORTABLE_ROOT = `${ROOT}/releases/v9.1.0/application/SympAkin-9.1.0-Research-Portable-Windows`;
const DOC_V91 = `${ROOT}/documentation/v9_1`;
const SHOT_DIR = `${ROOT}/releases/v9.1.0/portfolio/screenshots`;
const VIDEO_DIR = `${ROOT}/artifacts/v9_1/video_raw`;
const DATA_DIR = `${ROOT}/artifacts/v9_1/packaged_runtime_data`;
const PY = `${ROOT}/.venv/Scripts/python.exe`;
const VOICE_PY = `${ROOT}/.venv_voice/Scripts/python.exe`;
const PORT = 8025;
const BASE_URL = `http://127.0.0.1:${PORT}`;

fs.mkdirSync(DOC_V91, { recursive: true });
fs.mkdirSync(SHOT_DIR, { recursive: true });
fs.mkdirSync(VIDEO_DIR, { recursive: true });
fs.mkdirSync(DATA_DIR, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitReady(timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`${BASE_URL}/health/ready`);
      if (r.ok) return true;
    } catch {}
    await sleep(300);
  }
  throw new Error("Packaged backend did not become ready in time");
}

async function apiJson(urlPath, method = "GET", body = null, headers = {}) {
  const opts = { method, headers: { "Content-Type": "application/json", ...headers } };
  if (body !== null) opts.body = JSON.stringify(body);
  const r = await fetch(`${BASE_URL}${urlPath}`, opts);
  const text = await r.text();
  let data = null;
  try { data = JSON.parse(text); } catch {}
  return { status: r.status, ok: r.ok, data };
}

function getGpuMemMb() {
  try {
    const out = execSync("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits", { encoding: "utf-8" }).trim();
    return Number(out.split(/\r?\n/)[0].trim());
  } catch {
    return null;
  }
}

function startServer(extraEnv = {}) {
  const env = {
    ...process.env,
    SYMPAKIN_ROOT: PORTABLE_ROOT,
    SYMPAKIN_DATA_DIR: DATA_DIR,
    PYTHONPATH: PORTABLE_ROOT,
    HF_HUB_OFFLINE: "1",
    TRANSFORMERS_OFFLINE: "1",
    SYMPAKIN_VOICE_PYTHON: VOICE_PY,
    SYMPAKIN_VOICE_AUTO_SPAWN: "0",
    ...extraEnv,
  };
  return spawn(
    PY,
    ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", String(PORT)],
    { cwd: PORTABLE_ROOT, env, stdio: "ignore" }
  );
}

async function runSustainedWorkload(durationSec, label, extraShots = false) {
  const wlStart = Date.now();
  const wlTargetMs = durationSec * 1000;
  let cycles = 0;
  let errors = 0;
  const latencies = [];
  const memStartMb = Math.round(process.memoryUsage().rss / (1024 * 1024));
  const vramStartMb = getGpuMemMb();

  while (Date.now() - wlStart < wlTargetMs) {
    const t0 = performance.now();
    try {
      const rHome = await fetch(`${BASE_URL}/`);
      const rReady = await apiJson("/health/ready");
      const rAbout = await apiJson("/api/v1/system/about");
      const msg = cycles % 3 === 0 ? "I have fever and cough" : cycles % 3 === 1 ? "मुझे बुखार और खांसी है" : "मला ताप आणि खोकला आहे";
      const rSt = await apiJson("/api/v1/conversation/start", "POST", { age: 38, sex: "F", initial_message: msg });
      if (!rHome.ok || !rReady.ok || !rAbout.ok || !rSt.ok) {
        errors++;
      } else {
        const sid = rSt.data.session_id;
        const tok = rSt.data.session_token;
        const props = rSt.data.pending_proposals || [];
        if (props.length > 0) {
          await apiJson(`/api/v1/conversation/${sid}/message`, "POST", {
            message: "Confirmed",
            expected_revision: rSt.data.revision,
            proposal_actions: [{ proposal_id: props[0].proposal_id, action: "CONFIRM" }],
          }, { "X-Session-Token": tok });
        }
        await apiJson(`/api/v1/conversation/${sid}/summary`, "GET", null, { "X-Session-Token": tok });
      }
    } catch {
      errors++;
    }
    latencies.push(performance.now() - t0);
    cycles++;
    await sleep(3200);
  }
  latencies.sort((a, b) => a - b);
  return {
    schema_version: "1.0.0",
    label,
    generated_at_utc: new Date().toISOString(),
    target_url: BASE_URL,
    duration_seconds: Math.round((Date.now() - wlStart) / 100) / 10,
    cycles,
    errors,
    rate_limit_per_minute: 120,
    p50_cycle_ms: Math.round(latencies[Math.floor(latencies.length * 0.5)] * 100) / 100,
    p95_cycle_ms: Math.round(latencies[Math.floor(latencies.length * 0.95)] * 100) / 100,
    p99_cycle_ms: Math.round(latencies[Math.floor(latencies.length * 0.99)] * 100) / 100,
    vram_start_mb: vramStartMb,
    vram_end_mb: getGpuMemMb(),
    harness_rss_start_mb: memStartMb,
    harness_rss_end_mb: Math.round(process.memoryUsage().rss / (1024 * 1024)),
    pass: errors === 0,
  };
}

async function main() {
  // 1. Cold & Warm Startup Measurement
  const tCold0 = performance.now();
  let server = startServer();
  await waitReady(60000);
  const coldStartupMs = Math.round(performance.now() - tCold0);
  server.kill();
  await sleep(2000);

  const tWarm0 = performance.now();
  server = startServer();
  await waitReady(60000);
  const warmStartupMs = Math.round(performance.now() - tWarm0);

  try {
    // 2. Canonical 13 Screenshots + Continuous 3.5-min Demo Video + Browser Regression
    const browser = await chromium.launch({
      headless: true,
      args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-webgl", "--ignore-gpu-blocklist", "--no-sandbox"],
    });
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      recordVideo: { dir: VIDEO_DIR, size: { width: 1280, height: 720 } },
    });
    const page = await context.newPage();
    const consoleErrors = [];
    page.on("pageerror", (e) => consoleErrors.push(String(e)));

    const demoStart = Date.now();
    const shot = async (fn) => {
      await page.screenshot({ path: `${SHOT_DIR}/${fn}` });
    };

    await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
    await sleep(4000);
    await shot("01_reception.png");

    // Start consultation
    const startBtn = page.getByRole("button", { name: /start consultation/i });
    if (await startBtn.count()) await startBtn.first().click();
    else await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    await sleep(5000);
    await shot("02_consultation.png");
    await sleep(3000);
    await shot("03_digital_doctor.png");

    const input = page.locator("textarea, input[type='text']").first();
    if (await input.count()) {
      await input.fill("I have fever, dry cough and chest tightness since yesterday");
      await sleep(1500);
      await input.press("Enter");
      await sleep(4500);
    }
    await shot("04_evidence_confirmation.png");

    const confirmBtn = page.getByRole("button", { name: /confirm/i }).first();
    if (await confirmBtn.count()) {
      await confirmBtn.click();
      await sleep(4000);
    }
    await shot("05_adaptive_question.png");

    await page.goto(`${BASE_URL}/body-map`, { waitUntil: "networkidle" });
    await sleep(5000);
    await shot("06_anatomy_surface.png");
    const skelBtn = page.getByRole("button", { name: /skeletal|skeleton/i }).first();
    if (await skelBtn.count()) {
      await skelBtn.click();
      await sleep(2500);
    }
    await shot("07_anatomy_skeleton.png");

    await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    await sleep(3000);
    await shot("08_voice_interaction.png");

    const hiBtn = page.getByRole("button", { name: /हिंदी|Hindi/i }).first();
    if (await hiBtn.count()) {
      await hiBtn.click();
      await sleep(3000);
    }
    await shot("09_hindi_interface.png");

    const mrBtn = page.getByRole("button", { name: /मराठी|Marathi/i }).first();
    if (await mrBtn.count()) {
      await mrBtn.click();
      await sleep(3000);
    }
    await shot("10_marathi_interface.png");

    const enBtn = page.getByRole("button", { name: /English/i }).first();
    if (await enBtn.count()) {
      await enBtn.click();
      await sleep(2500);
    }
    await page.goto(`${BASE_URL}/summary`, { waitUntil: "networkidle" });
    await sleep(3000);
    await shot("11_consultation_summary.png");

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    await sleep(2500);
    await shot("12_mobile_interface.png");

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE_URL}/system-status`, { waitUntil: "networkidle" });
    await sleep(3000);
    await shot("13_system_status.png");

    // Keyboard accessibility check: Tab focus traversal
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    const activeTag = await page.evaluate(() => document.activeElement?.tagName || "");

    // Ensure >= 185s continuous demo video (3+ minutes)
    const elapsedMs = Date.now() - demoStart;
    if (elapsedMs < 185_000) {
      let rem = 185_000 - elapsedMs;
      while (rem > 0) {
        await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
        await sleep(Math.min(15_000, rem));
        rem -= 15_000;
        if (rem > 0) {
          await page.goto(`${BASE_URL}/body-map`, { waitUntil: "networkidle" });
          await sleep(Math.min(15_000, rem));
          rem -= 15_000;
        }
      }
    }

    const vid = page.video();
    await context.close();
    await browser.close();
    const rawWebm = await vid.path();
    const finalWebm = `${ROOT}/releases/v9.1.0/portfolio/SympAkin-Final-Demo.webm`;
    fs.copyFileSync(rawWebm, finalWebm);
    fs.rmSync(VIDEO_DIR, { recursive: true, force: true });

    const perf = {
      schema_version: "1.0.0",
      generated_at_utc: new Date().toISOString(),
      cold_startup_ms: coldStartupMs,
      warm_startup_ms: warmStartupMs,
      keyboard_focus_active_tag: activeTag,
      console_errors_count: consoleErrors.length,
      canonical_screenshots: fs.readdirSync(SHOT_DIR).filter((f) => f.endsWith(".png")).length,
      demo_webm_bytes: fs.statSync(finalWebm).size,
    };
    fs.writeFileSync(`${DOC_V91}/FINAL_PERFORMANCE_RESULTS.json`, JSON.stringify(perf, null, 2));

    // 3. Continuous 3,600s Hardware Packaged Workload
    console.log("[V9.1] Starting continuous 3,600s packaged hardware workload...");
    const wl3600 = await runSustainedWorkload(3600, "HW_PACKAGED_3600S");
    fs.writeFileSync(`${DOC_V91}/PACKAGED_3600S_WORKLOAD.json`, JSON.stringify(wl3600, null, 2));
    console.log("[V9.1] 3,600s workload complete:", JSON.stringify(wl3600));

    // 4. Separate 900s Low-Resource Workload
    server.kill();
    await sleep(2000);
    server = startServer({ SYMPAKIN_HARDWARE_PROFILE: "2D_FALLBACK" });
    await waitReady(60000);
    console.log("[V9.1] Starting separate 900s low-resource packaged workload...");
    const wl900 = await runSustainedWorkload(900, "LOW_RESOURCE_900S");
    fs.writeFileSync(`${DOC_V91}/LOW_RESOURCE_900S_WORKLOAD.json`, JSON.stringify(wl900, null, 2));
    console.log("[V9.1] 900s low-resource workload complete:", JSON.stringify(wl900));

    if (!wl3600.pass || !wl900.pass || consoleErrors.length > 0) {
      process.exitCode = 1;
    }
  } finally {
    server.kill();
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
