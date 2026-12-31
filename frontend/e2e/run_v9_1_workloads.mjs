import fs from "node:fs";
import { spawn, execSync } from "node:child_process";

const ROOT = "S:/SympAkin";
const PORTABLE_ROOT = `${ROOT}/releases/v9.1.0/application/SympAkin-9.1.0-Research-Portable-Windows`;
const DOC_V91 = `${ROOT}/documentation/v9_1`;
const DATA_DIR = `${ROOT}/artifacts/v9_1/packaged_runtime_data`;
const PY = `${ROOT}/.venv/Scripts/python.exe`;
const PORT = 8026;
const BASE_URL = `http://127.0.0.1:${PORT}`;

fs.mkdirSync(DOC_V91, { recursive: true });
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
    ...extraEnv,
  };
  return spawn(PY, ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", String(PORT)], {
    cwd: PORTABLE_ROOT,
    env,
    stdio: "ignore",
  });
}

async function runSustainedWorkload(durationSec, label) {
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
  let server = startServer();
  try {
    await waitReady(60000);
    console.log("[V9.1] Running continuous 3,600s packaged hardware workload...");
    const wl3600 = await runSustainedWorkload(3600, "HW_PACKAGED_3600S");
    fs.writeFileSync(`${DOC_V91}/PACKAGED_3600S_WORKLOAD.json`, JSON.stringify(wl3600, null, 2));
    console.log("[V9.1] 3,600s complete:", JSON.stringify(wl3600));

    server.kill();
    await sleep(2000);
    server = startServer({ SYMPAKIN_HARDWARE_PROFILE: "2D_FALLBACK" });
    await waitReady(60000);
    console.log("[V9.1] Running separate 900s low-resource workload...");
    const wl900 = await runSustainedWorkload(900, "LOW_RESOURCE_900S");
    fs.writeFileSync(`${DOC_V91}/LOW_RESOURCE_900S_WORKLOAD.json`, JSON.stringify(wl900, null, 2));
    console.log("[V9.1] 900s complete:", JSON.stringify(wl900));

    if (!wl3600.pass || !wl900.pass) process.exitCode = 1;
  } finally {
    server.kill();
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
