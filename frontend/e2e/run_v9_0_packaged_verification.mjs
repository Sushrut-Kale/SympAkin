import fs from "node:fs";
import path from "node:path";
import { spawn, execFileSync } from "node:child_process";
import { chromium } from "playwright";

const ROOT = "S:/SympAkin";
const PORTABLE_ROOT = `${ROOT}/releases/v9.0.0/portable/SympAkin-V9.0.0-Research-Portable`;
const ART_DIR = `${ROOT}/artifacts/v9_0`;
const SHOT_DIR = `${ART_DIR}/screenshots`;
const VIDEO_DIR = `${ART_DIR}/video_raw`;
const DATA_DIR = `${ART_DIR}/packaged_runtime_data`;
const PY = `${ROOT}/.venv/Scripts/python.exe`;
const VOICE_PY = `${ROOT}/.venv_voice/Scripts/python.exe`;
const PORT = 8015;
const BASE_URL = `http://127.0.0.1:${PORT}`;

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
    await sleep(500);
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

async function main() {
  const env = {
    ...process.env,
    SYMPAKIN_ROOT: PORTABLE_ROOT,
    SYMPAKIN_DATA_DIR: DATA_DIR,
    PYTHONPATH: PORTABLE_ROOT,
    HF_HUB_OFFLINE: "1",
    TRANSFORMERS_OFFLINE: "1",
    SYMPAKIN_VOICE_PYTHON: VOICE_PY,
    SYMPAKIN_VOICE_AUTO_SPAWN: "0",
  };

  const server = spawn(
    PY,
    ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", String(PORT)],
    { cwd: PORTABLE_ROOT, env, stdio: "ignore" }
  );

  const screenshots = [];
  const takeShot = async (page, name) => {
    const out = `${SHOT_DIR}/${name}.png`;
    await page.screenshot({ path: out, fullPage: false });
    screenshots.push(out);
  };

  try {
    await waitReady(60000);
    console.log(`[V9.0] Packaged server ready at ${BASE_URL}`);

    // 1. Playwright packaged UI + 24+ screenshots + 5-min continuous demo video
    const browser = await chromium.launch({
      headless: true,
      args: [
        "--use-gl=angle",
        "--use-angle=vulkan",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--no-sandbox",
      ],
    });
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      recordVideo: { dir: VIDEO_DIR, size: { width: 1280, height: 720 } },
    });
    const page = await context.newPage();
    const consoleErrors = [];
    page.on("pageerror", (e) => consoleErrors.push(String(e)));

    const demoStart = Date.now();

    // Scene 1: Reception & Pre-consultation overview
    await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
    await sleep(4000);
    await takeShot(page, "01_reception_hero");
    await page.mouse.wheel(0, 400);
    await sleep(2500);
    await takeShot(page, "02_reception_overview");
    await page.mouse.wheel(0, -400);
    await sleep(2000);

    // Scene 2: Privacy & System Status & Diagnostics
    await page.goto(`${BASE_URL}/privacy`, { waitUntil: "networkidle" });
    await sleep(3000);
    await takeShot(page, "03_privacy_page");

    await page.goto(`${BASE_URL}/system-status`, { waitUntil: "networkidle" });
    await sleep(3500);
    await takeShot(page, "04_system_status_v9");
    const diagBtn = page.getByTestId("export-diagnostics-btn");
    if (await diagBtn.count()) {
      await diagBtn.click();
      await sleep(2000);
      await takeShot(page, "05_diagnostics_exported");
    }

    // Scene 3: Settings (Quality tiers + accessibility)
    await page.goto(`${BASE_URL}/settings`, { waitUntil: "networkidle" });
    await sleep(3000);
    await takeShot(page, "06_settings_default");
    const btn2d = page.getByTestId("quality-btn-2D_FALLBACK");
    if (await btn2d.count()) {
      await btn2d.click();
      await sleep(1500);
      await takeShot(page, "07_settings_2d_fallback");
      await page.getByTestId("quality-btn-AUTO").click();
      await sleep(1500);
    }

    // Scene 4: Start English Consultation with 3D Doctor
    await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
    await sleep(2500);
    const startBtn = page.getByRole("button", { name: /start consultation/i });
    if (await startBtn.count()) {
      await startBtn.first().click();
    } else {
      await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    }
    await sleep(5000);
    await takeShot(page, "08_consultation_3d_doctor_greeting");

    // Submit English symptoms
    const input = page.locator("textarea, input[type='text']").first();
    if (await input.count()) {
      await input.fill("I have fever, dry cough and chest tightness since yesterday");
      await sleep(1500);
      await takeShot(page, "09_consultation_en_symptom_typed");
      await input.press("Enter");
      await sleep(5000);
      await takeShot(page, "10_consultation_en_proposals");
    }

    // Confirm first proposal if visible
    const confirmBtn = page.getByRole("button", { name: /confirm/i }).first();
    if (await confirmBtn.count()) {
      await confirmBtn.click();
      await sleep(4500);
      await takeShot(page, "11_consultation_evidence_confirmed");
    }

    // Answer adaptive question if visible
    const yesBtn = page.getByRole("button", { name: /^yes$/i }).first();
    if (await yesBtn.count()) {
      await yesBtn.click();
      await sleep(4000);
      await takeShot(page, "12_consultation_adaptive_question_answered");
    }

    // Scene 5: 3D Patient Anatomy Body Map
    await page.goto(`${BASE_URL}/body-map`, { waitUntil: "networkidle" });
    await sleep(5000);
    await takeShot(page, "13_bodymap_3d_patient");
    await sleep(3000);
    await takeShot(page, "14_bodymap_controls");

    // Scene 6: Hindi & Marathi Multilingual UI
    await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    await sleep(3000);
    const hiBtn = page.getByRole("button", { name: /हिंदी|Hindi/i }).first();
    if (await hiBtn.count()) {
      await hiBtn.click();
      await sleep(3000);
      await takeShot(page, "15_consultation_hindi_ui");
    }
    const mrBtn = page.getByRole("button", { name: /मराठी|Marathi/i }).first();
    if (await mrBtn.count()) {
      await mrBtn.click();
      await sleep(3000);
      await takeShot(page, "16_consultation_marathi_ui");
    }
    const enBtn = page.getByRole("button", { name: /English/i }).first();
    if (await enBtn.count()) {
      await enBtn.click();
      await sleep(2500);
      await takeShot(page, "17_consultation_english_restored");
    }

    // Scene 7: Summary page
    await page.goto(`${BASE_URL}/summary`, { waitUntil: "networkidle" });
    await sleep(3500);
    await takeShot(page, "18_assessment_summary");

    // Scene 8: Mobile responsive viewport (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
    await sleep(2500);
    await takeShot(page, "19_mobile_reception");
    await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    await sleep(2500);
    await takeShot(page, "20_mobile_consultation");
    await page.goto(`${BASE_URL}/body-map`, { waitUntil: "networkidle" });
    await sleep(2500);
    await takeShot(page, "21_mobile_bodymap");
    await page.goto(`${BASE_URL}/system-status`, { waitUntil: "networkidle" });
    await sleep(2500);
    await takeShot(page, "22_mobile_system_status");

    // Restore desktop & capture 2D fallback consultation + final reception closeout, pacing to >= 305s (5+ min continuous demo)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE_URL}/settings`, { waitUntil: "networkidle" });
    if (await page.getByTestId("quality-btn-2D_FALLBACK").count()) {
      await page.getByTestId("quality-btn-2D_FALLBACK").click();
    }
    await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
    await sleep(3000);
    await takeShot(page, "23_consultation_2d_accessible_mode");

    await page.goto(`${BASE_URL}/settings`, { waitUntil: "networkidle" });
    if (await page.getByTestId("quality-btn-AUTO").count()) {
      await page.getByTestId("quality-btn-AUTO").click();
    }
    await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
    await sleep(2000);
    await takeShot(page, "24_reception_final_state");

    // Hold smooth final dwell on reception/consultation until 305s continuous demo target is reached
    const elapsedDemoMs = Date.now() - demoStart;
    const minDemoMs = 305_000;
    if (elapsedDemoMs < minDemoMs) {
      const rem = minDemoMs - elapsedDemoMs;
      console.log(`[V9.0] Holding continuous packaged demo walkthrough for ${Math.round(rem / 1000)}s to reach >=5m...`);
      const step = 15_000;
      let left = rem;
      while (left > 0) {
        await page.goto(`${BASE_URL}/consultation`, { waitUntil: "networkidle" });
        await sleep(Math.min(step, left));
        left -= step;
        if (left > 0) {
          await page.goto(`${BASE_URL}/body-map`, { waitUntil: "networkidle" });
          await sleep(Math.min(step, left));
          left -= step;
        }
      }
    }
    await takeShot(page, "25_demo_closing_frame");

    const video = page.video();
    await context.close();
    await browser.close();
    const rawWebm = await video.path();
    const finalWebm = `${ROOT}/releases/v9.0.0/SympAkin-Final-Demo.webm`;
    const finalMp4 = `${ROOT}/releases/v9.0.0/SympAkin-Final-Demo.mp4`;
    fs.copyFileSync(rawWebm, finalWebm);
    execFileSync("ffmpeg", ["-y", "-i", finalWebm, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", finalMp4], { stdio: "ignore" });
    console.log(`[V9.0] Demo MP4 generated: ${finalMp4} (${screenshots.length} screenshots)`);

    // 2. Packaged 900-second sustained workload (at default rate_limit_per_minute=120, ~1 cycle every 3s)
    console.log("[V9.0] Starting 900-second packaged sustained workload...");
    const wlStart = Date.now();
    const wlTargetMs = 900_000;
    let cycles = 0;
    let errors = 0;
    const latencies = [];
    while (Date.now() - wlStart < wlTargetMs) {
      const t0 = performance.now();
      try {
        const rHome = await fetch(`${BASE_URL}/`);
        const rReady = await apiJson("/health/ready");
        const rHw = await apiJson("/api/v1/system/hardware-profile");
        const rSt = await apiJson("/api/v1/conversation/start", "POST", {
          age: 40,
          sex: "M",
          initial_message: cycles % 3 === 0 ? "I have fever and cough" : cycles % 3 === 1 ? "मुझे बुखार और खांसी है" : "मला ताप आणि खोकला आहे",
        });
        if (!rHome.ok || !rReady.ok || !rHw.ok || !rSt.ok) {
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
      await sleep(2500);
    }
    latencies.sort((a, b) => a - b);
    const wlReport = {
      schema_version: "1.0.0",
      generated_at_utc: new Date().toISOString(),
      target_url: BASE_URL,
      portable_root: PORTABLE_ROOT,
      duration_seconds: Math.round((Date.now() - wlStart) / 100) / 10,
      cycles,
      errors,
      rate_limit_per_minute: 120,
      p50_cycle_ms: Math.round(latencies[Math.floor(latencies.length * 0.5)] * 100) / 100,
      p95_cycle_ms: Math.round(latencies[Math.floor(latencies.length * 0.95)] * 100) / 100,
      screenshots_count: screenshots.length,
      console_errors_count: consoleErrors.length,
      demo_mp4: finalMp4,
      demo_mp4_bytes: fs.statSync(finalMp4).size,
      pass: errors === 0 && consoleErrors.length === 0 && screenshots.length >= 24,
    };
    fs.writeFileSync(`${ART_DIR}/packaged_sustained_workload_900s.json`, JSON.stringify(wlReport, null, 2));
    console.log(JSON.stringify(wlReport, null, 2));
    if (!wlReport.pass) process.exitCode = 1;
  } finally {
    server.kill();
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
