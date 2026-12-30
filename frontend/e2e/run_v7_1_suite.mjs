import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const ROOT = "S:\\SympAkin";
const ART = path.join(ROOT, "artifacts", "multilingual_v7_1");
const BENCH = path.join(ART, "benchmarks");
const EVAL = path.join(ART, "evaluation");
const SS = path.join(ART, "screenshots");
for (const d of [BENCH, EVAL, SS]) fs.mkdirSync(d, { recursive: true });

const BACKEND_URL = "http://127.0.0.1:8000";
const FRONTEND_URL = "http://127.0.0.1:4173";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForHttp(url, timeoutMs = 120_000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(url);
      if (r.ok) return true;
    } catch { /* retrying */ }
    await sleep(1000);
  }
  throw new Error(`Timeout waiting for ${url}`);
}

async function runCmd(cmd, args, cwd, env = process.env) {
  return new Promise((resolve, reject) => {
    const ch = spawn(cmd, args, { cwd, env, stdio: "inherit", shell: process.platform === "win32" });
    ch.on("close", (code) => (code === 0 ? resolve(0) : reject(new Error(`${cmd} exited ${code}`))));
    ch.on("error", reject);
  });
}

async function sampleRssMb() {
  return new Promise((resolve) => {
    const ch = spawn("powershell", [
      "-NoProfile", "-Command",
      "(Get-Process python,node,chrome -ErrorAction SilentlyContinue | Measure-Object -Property WorkingSet64 -Sum).Sum / 1MB"
    ]);
    let buf = "";
    ch.stdout.on("data", (d) => { buf += d.toString(); });
    ch.on("close", () => resolve(Math.round((parseFloat(buf.trim()) || 0) * 100) / 100));
    ch.on("error", () => resolve(0));
  });
}

async function stableMeasureTier(page, tierName) {
  if (!page.url().startsWith(FRONTEND_URL)) {
    await page.goto(`${FRONTEND_URL}/settings`, { waitUntil: "domcontentloaded" });
  } else {
    await page.getByRole("link", { name: "Settings", exact: true }).click();
  }
  await page.waitForSelector(`[data-testid="quality-btn-${tierName}"]`, { timeout: 15_000 });
  await page.getByTestId(`quality-btn-${tierName}`).click();
  await page.getByRole("link", { name: "Consultation Room", exact: true }).click();
  await page.waitForSelector("[data-testid='consultation-viewport']", { timeout: 20_000 });
  // Wait STRICTLY until WebGL scene is steady with NONZERO drawCalls AND triangles across 3 consecutive samples!
  let stable = null;
  let streak = 0;
  for (let i = 0; i < 40; i++) {
    await sleep(700);
    const p = await page.evaluate(() => window.__SYMPAKIN_PERF__ || null);
    const r = await page.evaluate(() => window.__SYMPAKIN_GL_RENDERER__ || "");
    if (p && p.drawCalls > 0 && p.triangles > 0 && p.fps > 0) {
      streak += 1;
      stable = { ...p, renderer: r };
      if (streak >= 3) break;
    } else {
      streak = 0;
    }
  }
  await page.screenshot({ path: path.join(SS, `v7_1_tier_${tierName}.png`) });
  return stable || { error: "No nonzero stable sample observed", fps: 0, drawCalls: 0, triangles: 0 };
}

async function main() {
  const backendLog = fs.openSync(path.join(EVAL, "backend_v7_1_live.log"), "w");
  const backendEnv = {
    ...process.env,
    PYTHONPATH: ROOT,
    SYMPAKIN_NLP_AUTO_SPAWN: "0",
    SYMPAKIN_VOICE_AUTO_SPAWN: "1",
    SYMPAKIN_VOICE_TTS_TIMEOUT_S: "120",
    SYMPAKIN_SESSION_DB_PATH: path.join(ART, "sessions", "v7_1_eval.sqlite"),
  };
  fs.mkdirSync(path.join(ART, "sessions"), { recursive: true });

  console.log("[SUITE] Starting backend + voice worker...");
  const be = spawn(path.join(ROOT, ".venv", "Scripts", "python.exe"), [
    "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000",
  ], { cwd: ROOT, env: backendEnv, stdio: ["ignore", backendLog, backendLog] });

  console.log("[SUITE] Starting Vite preview (dist/)...");
  const fe = spawn("npx", ["vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"], {
    cwd: path.join(ROOT, "frontend"), stdio: "ignore", shell: true,
  });

  try {
    await waitForHttp(`${BACKEND_URL}/health/ready`, 150_000);
    await waitForHttp(`${FRONTEND_URL}/`, 60_000);
    console.log("[SUITE] Backend & Frontend ready!");

    // 1. Run 52-scenario Playwright E2E suite
    console.log("[SUITE] Running v7_1_multilingual.spec.ts (52 scenarios)...");
    await runCmd("npx", ["playwright", "test", "e2e/v7_1_multilingual.spec.ts", "--workers=1"], path.join(ROOT, "frontend"), {
      ...process.env, SYMPAKIN_FRONTEND_URL: FRONTEND_URL, SYMPAKIN_BACKEND_URL: BACKEND_URL,
    });

    // 2. Stable hardware graphics benchmark (HIGH, BALANCED, LOW) + SwiftShader
    console.log("[SUITE] Running stable hardware graphics benchmark...");
    const hwBrowser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist"] });
    const hwPage = await (await hwBrowser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    const hwHIGH = await stableMeasureTier(hwPage, "HIGH");
    const hwBAL = await stableMeasureTier(hwPage, "BALANCED");
    const hwLOW = await stableMeasureTier(hwPage, "LOW");
    await hwBrowser.close();

    const swBrowser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader-webgl", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
    const swPage = await (await swBrowser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    const swLOW = await stableMeasureTier(swPage, "LOW");
    await swBrowser.close();

    const gfxOut = {
      timestamp: new Date().toISOString(),
      hardware_renderer: hwHIGH.renderer || "unknown",
      hardware_tiers: { HIGH: hwHIGH, BALANCED: hwBAL, LOW: hwLOW },
      software_renderer: swLOW.renderer || "unknown",
      software_perf: swLOW,
      discrete_gpu_note: "Check hardware_renderer honestly (Intel iGPU selected when laptop on battery/Optimus powers down RTX 5050).",
    };
    fs.writeFileSync(path.join(BENCH, "graphics_benchmark_v7_1.json"), JSON.stringify(gfxOut, null, 2));
    console.log("[SUITE] GFX:", JSON.stringify({ hw: gfxOut.hardware_renderer, HIGH: hwHIGH.fps, BAL: hwBAL.fps, LOW_tris: hwLOW.triangles, SW_fps: swLOW.fps }));

    // 3. Sustained >=900-second mixed-language workload (EN + HI + MR + Hinglish + Marathi-English + TTS + switching + deletion)
    console.log("[SUITE] Starting >=900s sustained mixed-language workload...");
    const targetSec = Number(process.env.SYMPAKIN_SUSTAINED_SECONDS || "910");
    const wStart = Date.now();
    const wBrowser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader-webgl", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
    const wPage = await (await wBrowser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    let cspErrors = 0; let pageErrors = 0; let apiErrors = 0;
    wPage.on("console", (m) => { if (m.type() === "error" && /content security policy|csp/i.test(m.text())) cspErrors += 1; });
    wPage.on("pageerror", () => { pageErrors += 1; });
    await wPage.goto(`${FRONTEND_URL}/consultation`, { waitUntil: "domcontentloaded" });
    await sleep(3000);

    const prompts = [
      { lang: "en", text: "I have fever and cough since 2 days.", voice: "am_michael", speak: "Please confirm if your fever started two days ago." },
      { lang: "hi", text: "मुझे बुखार और खांसी है, उल्टी नहीं है।", voice: "hm_omega", speak: "धन्यवाद। क्या आपको सांस लेने में तकलीफ है?" },
      { lang: "mr", text: "मला ताप आणि खोकला आहे, उलटी नाही.", voice: "mm_vivek", speak: "धन्यवाद. तुम्हाला धाप लागतेय का?" },
      { lang: "hi-en", text: "Mujhe fever nahi hai but headache hai.", voice: "am_michael", speak: "I have noted headache without fever." },
      { lang: "mr-en", text: "मला cough नाही पण chest मध्ये pain आहे.", voice: "mm_vivek", speak: "कृपया छातीतील दुखण्याची पुष्टी करा." },
    ];
    let cycles = 0;
    const samples = [];
    const latByLang = { en: [], hi: [], mr: [], "hi-en": [], "mr-en": [] };
    const ttsLats = [];

    while ((Date.now() - wStart) / 1000 < targetSec) {
      const p = prompts[cycles % prompts.length];
      try {
        const t0 = Date.now();
        const an = await fetch(`${BACKEND_URL}/api/v1/language/analyze`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: p.text, input_language: "AUTO", response_language: p.lang.slice(0, 2) }),
        });
        if (!an.ok) apiErrors += 1;
        latByLang[p.lang].push(Date.now() - t0);

        const stR = await fetch(`${BACKEND_URL}/api/v1/assessment/start`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ age: 35, sex: "F", chief_complaint: "fever" }),
        });
        if (!stR.ok) { apiErrors += 1; } else {
          const st = await stR.json();
          const hdr = { "Content-Type": "application/json", "X-Session-Token": st.session_token };
          await fetch(`${BACKEND_URL}/api/v1/language/${st.session_id}/preferences`, {
            method: "POST", headers: hdr, body: JSON.stringify({ response_language: p.lang.slice(0, 2) }),
          });
          // Synthesize TTS every 3rd cycle to stress audio + alignment continuously without stalling RAM
          if (cycles % 3 === 0) {
            const ts = Date.now();
            const tr = await fetch(`${BACKEND_URL}/api/v1/voice/synthesize`, {
              method: "POST", headers: hdr, body: JSON.stringify({ session_id: st.session_id, text: p.speak, voice_id: p.voice, speed: 1.0 }),
            });
            if (!tr.ok) apiErrors += 1;
            else ttsLats.push(Date.now() - ts);
          }
          await fetch(`${BACKEND_URL}/api/v1/assessment/${st.session_id}`, { method: "DELETE", headers: hdr });
        }
        // Toggle UI language button in live browser
        const btnId = p.lang.startsWith("hi") ? "lang-switch-hi" : p.lang.startsWith("mr") ? "lang-switch-mr" : "lang-switch-en";
        await wPage.getByTestId(btnId).click().catch(() => {});
      } catch { apiErrors += 1; }

      cycles += 1;
      if (cycles % 5 === 1) {
        const rss = await sampleRssMb();
        samples.push({ elapsed_sec: Math.round((Date.now() - wStart) / 1000), cycles, rss_mb: rss });
      }
      await sleep(1200);
    }
    await wBrowser.close();

    const durSec = Math.round(((Date.now() - wStart) / 1000) * 10) / 10;
    const rssVals = samples.map((s) => s.rss_mb).filter((v) => v > 0);
    const sustainedOut = {
      timestamp: new Date().toISOString(),
      duration_seconds: durSec,
      target_seconds: targetSec,
      cycles_completed: cycles,
      csp_console_errors: cspErrors,
      page_errors: pageErrors,
      api_errors: apiErrors,
      rss_start_mb: rssVals[0] ?? 0,
      rss_end_mb: rssVals[rssVals.length - 1] ?? 0,
      rss_max_mb: rssVals.length ? Math.max(...rssVals) : 0,
      rss_delta_mb: rssVals.length >= 2 ? Math.round((rssVals[rssVals.length - 1] - rssVals[0]) * 100) / 100 : 0,
      tts_calls: ttsLats.length,
      tts_p50_ms: ttsLats.length ? [...ttsLats].sort((a, b) => a - b)[Math.floor(ttsLats.length / 2)] : 0,
      analyze_mean_ms_by_lang: Object.fromEntries(
        Object.entries(latByLang).map(([k, v]) => [k, v.length ? Math.round((v.reduce((a, b) => a + b, 0) / v.length) * 10) / 10 : 0]),
      ),
      samples,
      pass: durSec >= 900 && cspErrors === 0 && pageErrors === 0 && apiErrors === 0,
    };
    fs.writeFileSync(path.join(BENCH, "sustained_900s_multilingual.json"), JSON.stringify(sustainedOut, null, 2));
    console.log(`[SUITE] SUSTAINED COMPLETE: ${durSec}s, ${cycles} cycles, csp=${cspErrors}, apiErr=${apiErrors}, pass=${sustainedOut.pass}`);
  } finally {
    try { be.kill(); } catch {}
    try { fe.kill(); } catch {}
    try { fs.closeSync(backendLog); } catch {}
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
