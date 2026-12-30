/* global console, process, setTimeout, window */
/** Capture clean uncontested RTX 5050 Vulkan hardware WebGL metrics for ALL 3 tiers (HIGH / BALANCED / LOW). */
import { chromium } from "@playwright/test";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const FRONTEND = path.resolve("S:\\SympAkin\\frontend");
const BENCH = path.resolve("S:\\SympAkin\\artifacts\\digital_human_v7_0_b\\benchmarks\\gpu_and_software_benchmark.json");
const UI_BASE = "http://127.0.0.1:4173";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const vite = spawn("cmd.exe", ["/c", "npx", "vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"], { cwd: FRONTEND, stdio: "ignore" });
  try {
    for (let i = 0; i < 30; i++) {
      try { const r = await globalThis.fetch(`${UI_BASE}/`); if (r.ok) break; } catch { /* retry */ }
      await sleep(500);
    }
    const browser = await chromium.launch({
      headless: true,
      args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist"],
    });
    try {
      const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
      const tiers = {};
      let renderer = "unknown";
      // Load consultation once via SPA so preferencesStore persists seamlessly across tier clicks
      await page.goto(`${UI_BASE}/consultation`, { waitUntil: "commit" });
      await page.waitForFunction(() => Boolean(window.__SYMPAKIN_FACIAL__?.clip_count >= 17), null, { timeout: 45000 });
      for (const t of ["HIGH", "BALANCED", "LOW"]) {
        await page.getByRole("link", { name: "Settings" }).click();
        await page.waitForSelector(`[data-testid='quality-btn-${t}']`, { timeout: 15000 });
        await page.getByTestId(`quality-btn-${t}`).click();
        await page.getByRole("link", { name: "Consultation Room" }).click();
        await page.waitForFunction(() => Boolean(window.__SYMPAKIN_FACIAL__?.clip_count >= 17), null, { timeout: 45000 });
        await page.locator("[data-testid='doctor-loading-indicator']").waitFor({ state: "hidden", timeout: 25000 }).catch(() => {});
        await page.waitForFunction(() => Boolean(window.__SYMPAKIN_PERF__ && window.__SYMPAKIN_PERF__.fps > 0 && window.__SYMPAKIN_PERF__.triangles > 0), null, { timeout: 30000 });
        await sleep(3000);
        renderer = await page.evaluate(() => String(window.__SYMPAKIN_GL_RENDERER__ || "unknown"));
        tiers[t] = await page.evaluate(() => window.__SYMPAKIN_PERF__);
        console.log(`TIER ${t}:`, JSON.stringify(tiers[t]));
      }
      const prev = JSON.parse(fs.readFileSync(BENCH, "utf-8"));
      prev.hardware_renderer = renderer;
      prev.is_hardware_gpu = !/swiftshader|llvmpipe/i.test(renderer);
      prev.hardware_tiers = tiers;
      prev.hardware_tiers_measured_at = new Date().toISOString();
      fs.writeFileSync(BENCH, JSON.stringify(prev, null, 2));
      console.log("Updated gpu_and_software_benchmark.json cleanly.");
    } finally {
      await browser.close();
    }
  } finally {
    try { spawn("taskkill", ["/PID", String(vite.pid), "/T", "/F"], { stdio: "ignore" }); } catch { /* ignore */ }
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
