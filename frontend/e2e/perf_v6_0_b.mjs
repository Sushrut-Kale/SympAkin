/* global process, document, window, console */
/**
 * V6.0-B Dual Renderer Benchmark (NVIDIA RTX 5050 Hardware Vulkan ANGLE vs SwiftShader Software WebGL).
 * Measures Doctor-Only, Anatomy-Only, and Combined Doctor+Anatomy across HIGH / BALANCED / LOW via SPA navigation
 * (fixing the V6.0-A page.goto() state-reset issue so LOD triangle reduction is accurately verified).
 */
import { chromium } from "playwright";
import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_PATH = path.resolve(__dirname, "../../documentation/v6_0_b/ANATOMY_PERF_MEASUREMENTS.json");
const BASE_URL = process.env.SYMPAKIN_E2E_URL || "http://127.0.0.1:5173";

async function measureMode(modeName, launchArgs) {
  const browser = await chromium.launch({ headless: true, args: launchArgs });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on("pageerror", (e) => console.error("PAGEERROR:", e.stack || e.message));
  page.on("console", (m) => { if (m.type() === "error") console.error("CONSOLE_ERR:", m.text()); });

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

  // Helper to change quality tier purely via SPA click (no full browser reload!)
  async function setQualityViaSpa(tier) {
    await page.locator('nav a[href="/settings"]').first().click();
    await page.getByTestId(`quality-btn-${tier}`).click();
    await page.waitForTimeout(200);
  }

  async function samplePerf(routeClickSelector, perfKey, waitMs = 1800) {
    if (routeClickSelector) {
      await page.locator(routeClickSelector).click();
    }
    await page.waitForFunction((k) => Boolean(window[k] && window[k].triangles > 0), perfKey, { timeout: 25_000 });
    await page.waitForTimeout(waitMs);
    return page.evaluate((k) => window[k], perfKey);
  }

  // Start one consultation session cleanly for Doctor-only & Combined Doctor+Anatomy measurements
  await page.getByTestId("start-consultation-btn").click();
  await page.waitForURL(/\/consultation\/sess_/);

  const results = {};
  for (const tier of ["HIGH", "BALANCED", "LOW"]) {
    await setQualityViaSpa(tier);
    console.error("STEP: back to consultation from settings", tier);
    // Navigate back to active Consultation room via sidebar/NavLink so in-memory session stays active
    await page.locator('nav a[href*="/consultation"]').first().click();
    await page.waitForTimeout(500);
    const doctorOnly = await samplePerf(null, "__SYMPAKIN_PERF__", 1400);
    console.error("STEP: inline bodymap open", tier);

    // Toggle inline Body Map alongside Doctor for Combined scene metrics
    const inlineBtn = page.getByTestId("toggle-inline-bodymap-btn");
    await page.evaluate(() => { window.__SYMPAKIN_ANATOMY_PERF__ = null; });
    if ((await inlineBtn.innerText()).includes("Inline Body Map")) {
      await inlineBtn.click();
    }
    await page.waitForFunction(() => Boolean(window.__SYMPAKIN_ANATOMY_PERF__ && window.__SYMPAKIN_ANATOMY_PERF__.triangles > 1000), null, { timeout: 25_000 });
    await page.waitForTimeout(1400);
    const combinedDoctor = await page.evaluate(() => window.__SYMPAKIN_PERF__);
    const combinedAnatomy = await page.evaluate(() => window.__SYMPAKIN_ANATOMY_PERF__);
    const combined = {
      doctor_fps: combinedDoctor?.fps ?? 0,
      anatomy_fps: combinedAnatomy?.fps ?? 0,
      fps: Math.min(combinedDoctor?.fps ?? 60, combinedAnatomy?.fps ?? 60),
      triangles: (combinedDoctor?.triangles ?? 0) + (combinedAnatomy?.triangles ?? 0),
      calls: (combinedDoctor?.calls ?? 0) + (combinedAnatomy?.drawCalls ?? combinedAnatomy?.calls ?? 0),
      geometries: (combinedDoctor?.geometries ?? 0) + (combinedAnatomy?.geometries ?? 0),
      tier,
    };
    console.error("STEP: inline bodymap hide", tier);
    if ((await inlineBtn.innerText()).includes("Hide Inline")) {
      await inlineBtn.click();
      await page.waitForTimeout(300);
    }

    console.error("STEP: click open-full-bodymap-link", tier);
    // Open standalone Body Map page via link & wait for loaded GLB surface mesh (triangles > 1000)
    await page.evaluate(() => { window.__SYMPAKIN_ANATOMY_PERF__ = null; });
    await page.getByTestId("open-full-bodymap-link").click();
    await page.waitForURL(/\/body-map/);
    try {
      await page.waitForFunction(() => Boolean(window.__SYMPAKIN_ANATOMY_PERF__ && window.__SYMPAKIN_ANATOMY_PERF__.triangles > 1000), null, { timeout: 15_000 });
    } catch (e) {
      const dbg = await page.evaluate(() => ({
        url: window.location.href,
        perf: window.__SYMPAKIN_ANATOMY_PERF__,
        rootText: document.body.innerText,
      }));
      console.error("DEBUG_TIMEOUT:", JSON.stringify(dbg));
      throw e;
    }
    await page.waitForTimeout(1200);
    const anatomySurface = await page.evaluate(() => window.__SYMPAKIN_ANATOMY_PERF__);

    // Measure anatomy with Skeletal layer toggled ON as well in HIGH tier
    let anatomySkeletal = null;
    if (tier === "HIGH") {
      await page.evaluate(() => { window.__SYMPAKIN_ANATOMY_PERF__ = null; });
      await page.getByTestId("layer-toggle-skeletal").click();
      await page.waitForFunction(() => Boolean(window.__SYMPAKIN_ANATOMY_PERF__ && window.__SYMPAKIN_ANATOMY_PERF__.triangles > 120000), null, { timeout: 25_000 });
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

  await browser.close();
  return { mode: modeName, gl: glInfo, tiers: results };
}

(async () => {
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
  fs.mkdirSync(path.dirname(OUT_PATH), { recursive: true });
  fs.writeFileSync(OUT_PATH, JSON.stringify(out, null, 2));
  console.log("SAVED PERF REPORT:", OUT_PATH);
})();
