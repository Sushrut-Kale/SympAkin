import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const ROOT = "S:\\SympAkin";
const ART = path.join(ROOT, "artifacts", "system_v8_1");
const BENCH = path.join(ART, "benchmarks");
const EVAL = path.join(ART, "evaluation");
const SESS = path.join(ART, "sessions");
for (const d of [BENCH, EVAL, SESS]) fs.mkdirSync(d, { recursive: true });

const BACKEND_URL = "http://127.0.0.1:8000";
const FRONTEND_URL = "http://127.0.0.1:4173";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForHttp(url, timeoutMs = 180_000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(url);
      if (r.ok) return Date.now() - start;
    } catch { /* retrying */ }
    await sleep(500);
  }
  throw new Error(`Timeout waiting for ${url}`);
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

async function sampleVramMb() {
  return new Promise((resolve) => {
    const ch = spawn("nvidia-smi", ["--query-gpu=name,memory.total,memory.used,memory.free", "--format=csv,noheader,nounits"]);
    let buf = "";
    ch.stdout.on("data", (d) => { buf += d.toString(); });
    ch.on("close", (code) => {
      if (code !== 0 || !buf.trim()) return resolve({ available: false });
      const parts = buf.trim().split("\n")[0].split(",").map((s) => s.trim());
      resolve({ available: true, gpu: parts[0], total_mb: Number(parts[1]), used_mb: Number(parts[2]), free_mb: Number(parts[3]) });
    });
    ch.on("error", () => resolve({ available: false }));
  });
}

function loadSampleEnWavB64() {
  const wavDir = path.join(ROOT, "artifacts", "multilingual_v7_1", "datasets", "fleurs", "extracted", "en_us", "dev");
  const stack = [wavDir];
  while (stack.length) {
    const cur = stack.pop();
    for (const ent of fs.readdirSync(cur, { withFileTypes: true })) {
      const fp = path.join(cur, ent.name);
      if (ent.isDirectory()) stack.push(fp);
      else if (ent.name.endsWith(".wav")) return fs.readFileSync(fp).toString("base64");
    }
  }
  return null;
}

async function main() {
  const logFd = fs.openSync(path.join(EVAL, "backend_v8_1_workloads.log"), "w");
  const env = {
    ...process.env,
    PYTHONPATH: ROOT,
    HF_HUB_OFFLINE: "1",
    TRANSFORMERS_OFFLINE: "1",
    SYMPAKIN_NLP_AUTO_SPAWN: "0",
    SYMPAKIN_VOICE_AUTO_SPAWN: "1",
    SYMPAKIN_VOICE_TTS_TIMEOUT_S: "45",
    SYMPAKIN_VOICE_ASR_TIMEOUT_S: "35",
    SYMPAKIN_MARATHI_TTS_Q8: "1",
    SYMPAKIN_ONNX_INTRA_THREADS: "6",
    SYMPAKIN_RATE_LIMIT_PER_MIN: "600",
    SYMPAKIN_SESSION_DB_PATH: path.join(SESS, "v8_1_workloads.sqlite"),
  };
  const be = spawn(path.join(ROOT, ".venv", "Scripts", "python.exe"), [
    "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000",
  ], { cwd: ROOT, env, stdio: ["ignore", logFd, logFd] });
  const fe = spawn("npx", ["vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"], {
    cwd: path.join(ROOT, "frontend"), stdio: "ignore", shell: true,
  });

  try {
    await waitForHttp(`${BACKEND_URL}/health/ready`, 180_000);
    await waitForHttp(`${FRONTEND_URL}/`, 60_000);
    const sampleWavB64 = loadSampleEnWavB64();

    // 1. Mandatory Continuous 3,600s Hardware WebGL Workload
    const hwTargetSec = Number(process.env.SYMPAKIN_V81_HW_SECONDS || "3600");
    console.log(`[V8.1] Starting continuous ${hwTargetSec}s NVIDIA Hardware WebGL workload...`);
    const hwStart = Date.now();
    const sBrowser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist"] });
    const sPage = await (await sBrowser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    let cspErr = 0; let pageErr = 0; let apiErr = 0; let ttsTimeouts = 0;
    sPage.on("console", (m) => { if (m.type() === "error" && /content security policy|csp/i.test(m.text())) cspErr += 1; });
    sPage.on("pageerror", () => { pageErr += 1; });
    await sPage.goto(`${FRONTEND_URL}/consultation`, { waitUntil: "domcontentloaded" });
    await sleep(2500);

    let cycles = 0; let asrCalls = 0; let ttsCalls = 0; let nlpCalls = 0;
    const hwSamples = [];
    const ttsLats = [];
    const asrLats = [];
    const prompts = [
      { lang: "en", text: "I have fever and cough since 2 days.", voice: "am_michael", speak: "Please confirm if your fever started two days ago." },
      { lang: "hi", text: "शायद मुझे त्वचा पर चकत्ते है।", voice: "hm_omega", speak: "धन्यवाद। क्या आपको सांस लेने में तकलीफ है?" },
      { lang: "mr", text: "माझ्या उजव्या गुडघ्यात दुखतंय.", voice: "mm_vivek", speak: "धन्यवाद. तुमच्या लक्षणांबद्दल आणखी एक प्रश्न विचारतो." },
    ];

    while ((Date.now() - hwStart) / 1000 < hwTargetSec) {
      const p = prompts[cycles % prompts.length];
      try {
        const an = await fetch(`${BACKEND_URL}/api/v1/language/analyze`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: p.text, input_language: "AUTO", response_language: p.lang }),
        });
        nlpCalls += 1;
        if (!an.ok) apiErr += 1;

        const stR = await fetch(`${BACKEND_URL}/api/v1/assessment/start`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ age: 35, sex: "F", chief_complaint: "fever" }),
        });
        if (!stR.ok) { apiErr += 1; } else {
          const st = await stR.json();
          const hdr = { "Content-Type": "application/json", "X-Session-Token": st.session_token };
          await fetch(`${BACKEND_URL}/api/v1/language/${st.session_id}/preferences`, {
            method: "POST", headers: hdr, body: JSON.stringify({ response_language: p.lang }),
          });
          await fetch(`${BACKEND_URL}/api/v1/assessment/${st.session_id}/answer`, {
            method: "POST", headers: hdr, body: JSON.stringify({ evidence_id: "E_201", presence_status: "PRESENT", expected_revision: st.revision }),
          });
          await fetch(`${BACKEND_URL}/api/v1/assessment/${st.session_id}/next-question`, { headers: hdr });
          if (cycles % 6 === 0 && sampleWavB64) {
            const ta = Date.now();
            const ar = await fetch(`${BACKEND_URL}/api/v1/voice/transcribe`, {
              method: "POST", headers: hdr, body: JSON.stringify({ session_id: st.session_id, audio_base64: sampleWavB64, content_type: "audio/wav", language: "en" }),
            });
            asrCalls += 1;
            if (!ar.ok) apiErr += 1; else asrLats.push(Date.now() - ta);
          }
          if (cycles % 3 === 0) {
            const ts = Date.now();
            const tr = await fetch(`${BACKEND_URL}/api/v1/voice/synthesize`, {
              method: "POST", headers: hdr, body: JSON.stringify({ session_id: st.session_id, text: p.speak, voice_id: p.voice, speed: 1.0 }),
            });
            ttsCalls += 1;
            if (!tr.ok) { apiErr += 1; if (tr.status === 503 || tr.status === 504) ttsTimeouts += 1; }
            else ttsLats.push(Date.now() - ts);
          }
          if (cycles % 10 === 0) {
            await fetch(`${BACKEND_URL}/api/v1/anatomy/${st.session_id}/observe`, {
              method: "POST", headers: hdr, body: JSON.stringify({ observations: [{ region_id: "chest_center", symptom_type: "pain", presence_status: "PRESENT" }], confirm: false }),
            }).catch(() => {});
          }
          await fetch(`${BACKEND_URL}/api/v1/assessment/${st.session_id}`, { method: "DELETE", headers: hdr });
        }
        await sPage.getByTestId(`lang-switch-${p.lang}`).click().catch(() => {});
      } catch { apiErr += 1; }

      cycles += 1;
      if (cycles % 12 === 1) {
        const rss = await sampleRssMb();
        const vram = await sampleVramMb();
        const perf = await sPage.evaluate(() => window.__SYMPAKIN_PERF__ || null).catch(() => null);
        const hr = await fetch(`${BACKEND_URL}/health/ready`).then((r) => r.json()).catch(() => ({}));
        hwSamples.push({
          elapsed_sec: Math.round((Date.now() - hwStart) / 1000),
          cycles, rss_mb: rss,
          vram_used_mb: vram.available ? vram.used_mb : null,
          fps: perf?.fps ?? null,
          sqlite_ok: hr.sqlite_integrity_ok ?? null,
        });
      }
      await sleep(1200);
    }
    const finalReady = await fetch(`${BACKEND_URL}/health/ready`).then((r) => r.json()).catch(() => ({}));
    const finalVoice = await fetch(`${BACKEND_URL}/api/v1/voice/status`).then((r) => r.json()).catch(() => ({}));
    await sBrowser.close();

    const hwDur = Math.round(((Date.now() - hwStart) / 1000) * 10) / 10;
    const rssVals = hwSamples.map((s) => s.rss_mb).filter((v) => v > 0);
    const vramVals = hwSamples.map((s) => s.vram_used_mb).filter((v) => typeof v === "number");
    const hwOut = {
      timestamp: new Date().toISOString(),
      duration_seconds: hwDur,
      target_seconds: hwTargetSec,
      cycles_completed: cycles,
      asr_calls: asrCalls,
      tts_calls: ttsCalls,
      nlp_calls: nlpCalls,
      api_errors: apiErr,
      tts_timeouts: ttsTimeouts,
      csp_errors: cspErr,
      page_errors: pageErr,
      worker_restarts: finalVoice.restart_count ?? 0,
      sqlite_integrity_ok: finalReady.sqlite_integrity_ok ?? false,
      rss_start_mb: rssVals[0] ?? 0,
      rss_end_mb: rssVals[rssVals.length - 1] ?? 0,
      rss_max_mb: rssVals.length ? Math.max(...rssVals) : 0,
      vram_start_mb: vramVals[0] ?? null,
      vram_end_mb: vramVals[vramVals.length - 1] ?? null,
      vram_max_mb: vramVals.length ? Math.max(...vramVals) : null,
      tts_p50_ms: ttsLats.length ? [...ttsLats].sort((a, b) => a - b)[Math.floor(ttsLats.length / 2)] : 0,
      asr_p50_ms: asrLats.length ? [...asrLats].sort((a, b) => a - b)[Math.floor(asrLats.length / 2)] : 0,
      samples: hwSamples,
      pass: hwDur >= hwTargetSec - 5 && apiErr === 0 && ttsTimeouts === 0 && cspErr === 0 && pageErr === 0 && Boolean(finalReady.sqlite_integrity_ok),
    };
    fs.writeFileSync(path.join(BENCH, "sustained_3600s_workload_v8_1.json"), JSON.stringify(hwOut, null, 2));
    console.log(`[V8.1] 3600S HARDWARE COMPLETE: ${hwDur}s, cycles=${cycles}, apiErr=${apiErr}, ttsTimeouts=${ttsTimeouts}, pass=${hwOut.pass}`);

    // 2. Separate 900s Low-Resource Workload
    const lrTargetSec = Number(process.env.SYMPAKIN_V81_LR_SECONDS || "900");
    console.log(`[V8.1] Starting separate ${lrTargetSec}s Low-Resource Workload...`);
    const lrStart = Date.now();
    const lrBrowser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader-webgl", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
    const lrPage = await (await lrBrowser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    let lrCsp = 0; let lrPageErr = 0; let lrApiErr = 0; let lrTimeouts = 0; let lrMrTts = 0;
    lrPage.on("console", (m) => { if (m.type() === "error" && /content security policy|csp/i.test(m.text())) lrCsp += 1; });
    lrPage.on("pageerror", () => { lrPageErr += 1; });
    await lrPage.goto(`${FRONTEND_URL}/consultation`, { waitUntil: "domcontentloaded" });
    await sleep(2500);

    let lrCycles = 0;
    const lrMrLats = [];
    const lrSamples = [];
    while ((Date.now() - lrStart) / 1000 < lrTargetSec) {
      try {
        if (lrCycles === 2) {
          await lrPage.getByTestId("switch-2d-from-sw-btn").click().catch(() => {});
        }
        const stR = await fetch(`${BACKEND_URL}/api/v1/assessment/start`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ age: 40, sex: "M", chief_complaint: "cough" }),
        });
        if (!stR.ok) { lrApiErr += 1; } else {
          const st = await stR.json();
          const hdr = { "Content-Type": "application/json", "X-Session-Token": st.session_token };
          await fetch(`${BACKEND_URL}/api/v1/language/analyze`, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: "मला ताप, खोकला आणि धाप लागतेय.", input_language: "AUTO", response_language: "mr" }),
          });
          const ts = Date.now();
          const mrR = await fetch(`${BACKEND_URL}/api/v1/voice/synthesize`, {
            method: "POST", headers: hdr,
            body: JSON.stringify({ session_id: st.session_id, text: "तातडीची सुरक्षा सूचना: कृपया त्वरित वैद्यकीय मदत घ्या.", voice_id: "mm_vivek", speed: 1.0 }),
          });
          lrMrTts += 1;
          if (!mrR.ok) { lrApiErr += 1; if (mrR.status === 503 || mrR.status === 504) lrTimeouts += 1; }
          else lrMrLats.push(Date.now() - ts);
          if (lrCycles % 8 === 0) {
            await fetch(`${BACKEND_URL}/api/v1/voice/cancel`, { method: "POST", headers: hdr, body: JSON.stringify({ session_id: st.session_id }) });
          }
          await fetch(`${BACKEND_URL}/api/v1/assessment/${st.session_id}`, { method: "DELETE", headers: hdr });
        }
      } catch { lrApiErr += 1; }
      lrCycles += 1;
      if (lrCycles % 10 === 1) {
        lrSamples.push({ elapsed_sec: Math.round((Date.now() - lrStart) / 1000), cycles: lrCycles, rss_mb: await sampleRssMb() });
      }
      await sleep(1000);
    }
    await lrBrowser.close();

    const lrDur = Math.round(((Date.now() - lrStart) / 1000) * 10) / 10;
    const lrSorted = [...lrMrLats].sort((a, b) => a - b);
    const lrOut = {
      timestamp: new Date().toISOString(),
      duration_seconds: lrDur,
      target_seconds: lrTargetSec,
      cycles_completed: lrCycles,
      marathi_q8_tts_calls: lrMrTts,
      marathi_q8_p50_ms: lrSorted.length ? lrSorted[Math.floor(lrSorted.length / 2)] : 0,
      marathi_q8_p95_ms: lrSorted.length ? lrSorted[Math.floor(lrSorted.length * 0.95)] : 0,
      tts_timeouts: lrTimeouts,
      api_errors: lrApiErr,
      csp_errors: lrCsp,
      page_errors: lrPageErr,
      samples: lrSamples,
      pass: lrDur >= lrTargetSec - 5 && lrApiErr === 0 && lrTimeouts === 0 && lrCsp === 0 && lrPageErr === 0,
    };
    fs.writeFileSync(path.join(BENCH, "low_resource_900s_workload_v8_1.json"), JSON.stringify(lrOut, null, 2));
    console.log(`[V8.1] 900S LOW-RESOURCE COMPLETE: ${lrDur}s, cycles=${lrCycles}, mr_tts=${lrMrTts}, timeouts=${lrTimeouts}, pass=${lrOut.pass}`);
  } finally {
    try { be.kill(); } catch {}
    try { fe.kill(); } catch {}
    try { fs.closeSync(logFd); } catch {}
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
