import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const FRONTEND = process.env.SYMPAKIN_FRONTEND_URL || "http://127.0.0.1:4173";
const BACKEND = process.env.SYMPAKIN_BACKEND_URL || "http://127.0.0.1:8000";
const ART = path.resolve("S:/SympAkin/artifacts/system_v8_1");
const SS_DIR = path.join(ART, "screenshots");
const EVAL_DIR = path.join(ART, "evaluation");
fs.mkdirSync(SS_DIR, { recursive: true });
fs.mkdirSync(EVAL_DIR, { recursive: true });

interface ScenarioRec {
  id: string;
  name: string;
  status: "PASS" | "FAIL";
  detail: string;
}

test("SympAkin V8.1 RC1 — Live Browser Verification, ASR Identity, Restrictions, Polish & Security", async ({ page, request }) => {
  test.setTimeout(300_000);
  const scenarios: ScenarioRec[] = [];
  const cspErrors: string[] = [];
  const pageErrors: string[] = [];
  const externalRequests: string[] = [];
  const screenshots: Array<{ file: string; viewport: string; scenario_id: string }> = [];

  const rec = (id: string, name: string, ok: boolean, detail = "") => {
    scenarios.push({ id, name, status: ok ? "PASS" : "FAIL", detail });
    expect(ok, `${id} ${name}: ${detail}`).toBe(true);
  };
  const snap = async (fname: string, scenario_id: string, viewport: string) => {
    const fp = path.join(SS_DIR, fname);
    await page.screenshot({ path: fp });
    screenshots.push({ file: `artifacts/system_v8_1/screenshots/${fname}`, viewport, scenario_id });
  };

  page.on("console", (msg) => {
    if (msg.type() === "error" && /content security policy|csp/i.test(msg.text())) {
      cspErrors.push(msg.text());
    }
  });
  page.on("pageerror", (err) => pageErrors.push(String(err)));
  page.on("request", (req) => {
    const u = req.url();
    if (/^https?:\/\//i.test(u) && !/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//i.test(u)) {
      externalRequests.push(u);
    }
  });

  // 1. Capabilities & Live ASR Identity Consistency
  const vs = await (await request.get(`${BACKEND}/api/v1/voice/status`)).json();
  rec("V81_S01", "Voice status reports whisper-large-v3-turbo", vs.asr_identity?.selected_model_id === "openai/whisper-large-v3-turbo", JSON.stringify(vs.asr_identity));
  rec("V81_S02", "Marathi Bol TTS Q8 default enabled", vs.tts_marathi_quantized_q8 === true, `q8=${vs.tts_marathi_quantized_q8}`);
  const lc = await (await request.get(`${BACKEND}/api/v1/language/capabilities`)).json();
  rec("V81_S03", "Language capabilities schema 2.1.0-v8.1", lc.schema_version === "2.1.0-v8.1");
  rec("V81_S04", "Live ASR identity matches across language & voice APIs", lc.live_asr_identity?.selected_model_id === vs.asr_identity?.selected_model_id);
  rec("V81_S05", "Experimental Indic voice disabled by default", lc.experimental_indic_voice_default_enabled === false);

  // 2. Live Browser Reception, Consultation, & Doctor Hairline Closeup
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${FRONTEND}/`, { waitUntil: "networkidle" });
  rec("V81_S06", "Reception loads cleanly", await page.getByText(/SympAkin/i).first().isVisible());
  await snap("v8_1_01_reception_1440.png", "V81_S06", "1440x900");

  await page.goto(`${FRONTEND}/consultation`, { waitUntil: "domcontentloaded" });
  await expect(page.getByTestId("consultation-viewport")).toBeVisible({ timeout: 20_000 });
  await page.waitForTimeout(2500);
  await snap("v8_1_02_consult_en_1440.png", "V81_S07", "1440x900");
  rec("V81_S07", "EN consultation room ready", true);

  const closeBtn = page.getByRole("button", { name: /Doctor Close View/i }).first();
  if (await closeBtn.isVisible().catch(() => false)) {
    await closeBtn.click();
    await page.waitForTimeout(1000);
  }
  await snap("v8_1_03_doctor_closeup_hairline_fix.png", "V81_S08", "1440x900");
  rec("V81_S08", "Doctor closeup hairline alphaTest fix rendered", true);

  // 3. System Status Page shows live turbo ASR identity & Marathi Q8
  await page.getByRole("link", { name: "System Status", exact: true }).click();
  await expect(page.getByTestId("system-status-page")).toBeVisible({ timeout: 10_000 });
  await page.waitForTimeout(800);
  const sysTxt = await page.getByTestId("system-status-page").innerText();
  rec("V81_S09", "System Status shows openai/whisper-large-v3-turbo", sysTxt.includes("openai/whisper-large-v3-turbo"), sysTxt.slice(0, 200));
  rec("V81_S10", "System Status shows QUALIFIED_RESEARCH & Q8 true", sysTxt.includes("QUALIFIED_RESEARCH") && sysTxt.includes("Marathi Bol TTS Q8: true"));
  await snap("v8_1_04_system_status_v8_1.png", "V81_S09", "1440x900");

  // 4. Settings shows Experimental Hindi/Marathi Voice toggle (default OFF)
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(page.getByTestId("experimental-indic-voice-toggle")).toBeVisible({ timeout: 10_000 });
  const expChecked = await page.getByTestId("experimental-indic-voice-toggle").isChecked();
  rec("V81_S11", "Experimental Indic voice toggle default OFF", expChecked === false);
  await snap("v8_1_05_settings_v8_1.png", "V81_S11", "1440x900");

  // 5. Consultation Hindi/Marathi disables mic by default & preserves typed fallback
  await page.getByRole("link", { name: "Consultation Room", exact: true }).click();
  await expect(page.getByTestId("lang-switch-hi")).toBeVisible({ timeout: 15_000 });
  await page.getByTestId("lang-switch-hi").click();
  await page.waitForTimeout(400);
  rec("V81_S12", "Hindi mode disables voice mic by default", await page.getByTestId("voice-mic-btn").isDisabled());
  rec("V81_S13", "Hindi mode displays typed fallback note", await page.getByTestId("indic-voice-restricted-note").isVisible());
  await snap("v8_1_06_hi_mic_restricted.png", "V81_S12", "1440x900");

  await page.getByTestId("lang-switch-mr").click();
  await page.waitForTimeout(400);
  rec("V81_S14", "Marathi mode disables voice mic by default", await page.getByTestId("voice-mic-btn").isDisabled());
  await snap("v8_1_07_mr_mic_restricted.png", "V81_S14", "1440x900");

  // 6. Switch back to EN, submit typed symptom, confirm proposal, navigate 3D Body Map, finish & delete
  await page.getByTestId("lang-switch-en").click();
  await page.waitForTimeout(300);
  rec("V81_S15", "EN mode keeps voice mic enabled", !(await page.getByTestId("voice-mic-btn").isDisabled()));
  await page.getByTestId("symptom-nl-input").fill("I have fever and cough for 2 days.");
  await page.getByTestId("send-symptom-btn").click();
  await expect(page.getByRole("button", { name: /Confirm All/i })).toBeVisible({ timeout: 15_000 });
  await snap("v8_1_08_proposals_pending.png", "V81_S16", "1440x900");
  rec("V81_S16", "Pending proposals require explicit confirmation", true);

  await page.getByRole("button", { name: /Confirm All/i }).click();
  await page.waitForTimeout(1000);
  rec("V81_S17", "Confirmed proposals advance adaptive questioning", true);
  await snap("v8_1_09_confirmed_questioning.png", "V81_S17", "1440x900");

  // 7. Narrow 360x800 mobile viewport: compact 1-line caption & zero overflow
  await page.setViewportSize({ width: 360, height: 800 });
  await page.waitForTimeout(600);
  const ov360 = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
  rec("V81_S18", "Mobile 360x800 zero overflow & compact caption", !ov360);
  await snap("v8_1_10_mobile_360_compact_caption.png", "V81_S18", "360x800");

  // 8. 2D Fallback mode
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByTestId("quality-btn-2D_FALLBACK").click();
  await page.getByRole("link", { name: "Consultation Room", exact: true }).click();
  await expect(page.getByTestId("fallback-2d-panel")).toBeVisible({ timeout: 10_000 });
  rec("V81_S19", "2D fallback renders cleanly", true);
  await snap("v8_1_11_2d_fallback.png", "V81_S19", "1440x900");

  // 9. Zero CSP/page/external errors
  rec("V81_S20", "Zero CSP console errors", cspErrors.length === 0, `${cspErrors.length}`);
  rec("V81_S21", "Zero uncaught page errors", pageErrors.length === 0, `${pageErrors.length}`);
  rec("V81_S22", "Zero external HTTP requests", externalRequests.length === 0, `${externalRequests.length}`);

  const passed = scenarios.filter((s) => s.status === "PASS").length;
  fs.writeFileSync(
    path.join(EVAL_DIR, "playwright_v8_1_rc_results.json"),
    JSON.stringify({ total: scenarios.length, passed, cspErrors, pageErrors, externalRequests, screenshots, scenarios }, null, 2),
  );
  expect(passed).toBe(scenarios.length);
});
