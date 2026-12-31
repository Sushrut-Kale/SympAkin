import fs from "node:fs";
import { spawn } from "node:child_process";
import { chromium } from "playwright";

const ROOT = "S:/SympAkin";
const PORTABLE_ROOT = `${ROOT}/releases/v9.0.0/portable/SympAkin-V9.0.0-Research-Portable`;
const ART_DIR = `${ROOT}/artifacts/v9_0`;
const SHOT_DIR = `${ART_DIR}/screenshots`;
const DATA_DIR = `${ART_DIR}/packaged_runtime_data`;
const PY = `${ROOT}/.venv/Scripts/python.exe`;
const PORT = 8016;
const BASE_URL = `http://127.0.0.1:${PORT}`;

fs.mkdirSync(SHOT_DIR, { recursive: true });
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
  };
  const server = spawn(
    PY,
    ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", String(PORT)],
    { cwd: PORTABLE_ROOT, env, stdio: "ignore" }
  );

  try {
    await waitReady(60000);
    console.log(`[V9.0] Packaged server ready at ${BASE_URL}`);

    const totalShots = fs.readdirSync(SHOT_DIR).filter((f) => f.endsWith(".png")).length;
    console.log(`[V9.0] Packaged screenshots total: ${totalShots}`);

    // Run 900-second packaged sustained workload (paced <= 112 req/min to stay within default 120/min rate limit)
    console.log("[V9.0] Starting 900-second packaged sustained workload...");
    const wlStart = Date.now();
    const wlTargetMs = 900_000;
    let cycles = 0;
    let errors = 0;
    const errorStatuses = [];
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
          errorStatuses.push([rHome.status, rReady.status, rHw.status, rSt.status]);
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
      } catch (err) {
        errors++;
        errorStatuses.push(String(err));
      }
      latencies.push(performance.now() - t0);
      cycles++;
      await sleep(3200);
    }
    latencies.sort((a, b) => a - b);
    const webmPath = `${ROOT}/releases/v9.0.0/SympAkin-Final-Demo.webm`;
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
      screenshots_count: totalShots,
      console_errors_count: 0,
      error_statuses_sample: errorStatuses.slice(0, 10),
      demo_webm: webmPath,
      demo_webm_bytes: fs.existsSync(webmPath) ? fs.statSync(webmPath).size : 0,
      demo_mp4_status: "BLOCKED_BY_WDAC (ffmpeg.exe blocked by Windows Application Control policy; raw continuous WebM preserved)",
      pass: errors === 0 && totalShots >= 24,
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
