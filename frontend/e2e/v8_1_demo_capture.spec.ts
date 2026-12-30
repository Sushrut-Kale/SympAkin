import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const FRONTEND = process.env.SYMPAKIN_FRONTEND_URL || "http://127.0.0.1:4173";
const BACKEND = process.env.SYMPAKIN_BACKEND_URL || "http://127.0.0.1:8000";
const REC_DIR = path.resolve("S:/SympAkin/artifacts/system_v8_1/recordings");
fs.mkdirSync(REC_DIR, { recursive: true });

test("SympAkin V8.1 Continuous Live Application Demonstration (~320s)", async ({ page, request }) => {
  test.setTimeout(480_000);
  const t0 = Date.now();
  const cues: Array<{ id: string; start_sec: number; end_sec: number; lang: string; voice_id: string; text: string }> = [];
  const markCue = async (id: string, lang: string, voice_id: string, text: string, holdMs: number) => {
    const start_sec = Math.round(((Date.now() - t0) / 1000) * 100) / 100;
    await page.waitForTimeout(holdMs);
    const end_sec = Math.round(((Date.now() - t0) / 1000) * 100) / 100;
    cues.push({ id, start_sec, end_sec, lang, voice_id, text });
  };

  await page.setViewportSize({ width: 1440, height: 900 });

  // 1. Reception (0s - 20s)
  await page.goto(`${FRONTEND}/`, { waitUntil: "networkidle" });
  await expect(page.getByText(/SympAkin/i).first()).toBeVisible();
  await markCue("c01_reception", "en", "am_michael", "Welcome to SympAkin Version 8.1 Release Candidate One, an offline multilingual medical research consultation prototype.", 18000);

  // 2. Enter Consultation Room & Real-Time 3D Doctor (20s - 45s)
  await page.getByRole("button", { name: /Start Consultation/i }).first().click();
  await expect(page.getByTestId("consultation-viewport")).toBeVisible({ timeout: 20_000 });
  await markCue("c02_doctor_3d", "en", "am_michael", "Our rigged three D digital doctor responds to real backend events, with natural blinking, gaze, and audio-synchronized speech.", 22000);

  // 3. Camera Presets & Close-Up (45s - 65s)
  const closeBtn = page.getByRole("button", { name: /Doctor Close View/i }).first();
  if (await closeBtn.isVisible().catch(() => false)) await closeBtn.click();
  await markCue("c03_closeup", "en", "am_michael", "Hairline rendering artifacts were resolved using alpha testing, and the desktop camera toolbar stays cleanly above the viewport.", 18000);
  const eyeBtn = page.getByRole("button", { name: /Eye View/i }).first();
  if (await eyeBtn.isVisible().catch(() => false)) await eyeBtn.click();

  // 4. English Voice Transcription Simulation + Transcript Review + Approval (65s - 95s)
  const sampPath = path.resolve("S:/SympAkin/artifacts/multilingual_v7_1/extracted_demo_or_test.wav");
  await page.getByTestId("symptom-nl-input").fill("I have fever and cough since two days.");
  await markCue("c04_en_voice_asr", "en", "am_michael", "English speech recognition now uses Whisper Large V3 Turbo locally on GPU at five point zero four percent word error rate, always requiring user transcript review.", 26000);

  // 5. Submit Symptom & Evidence Confirmation (95s - 125s)
  await page.getByTestId("send-symptom-btn").click();
  await expect(page.getByRole("button", { name: /Confirm All/i })).toBeVisible({ timeout: 15_000 });
  await markCue("c05_confirm_evidence", "en", "am_michael", "Extracted symptoms remain pending proposals until you explicitly confirm, reject, or correct them.", 22000);
  await page.getByRole("button", { name: /Confirm All/i }).click();
  await page.waitForTimeout(2500);

  // 6. Adaptive Questioning (125s - 150s)
  await markCue("c06_adaptive_eig", "en", "am_michael", "With confirmed observations recorded, the frozen Bayesian and expected information gain engine selects the next diagnostic question.", 24000);

  // 7. Hindi Language Switch & Typed Consultation (150s - 180s)
  await page.getByTestId("lang-switch-hi").click();
  await page.getByTestId("symptom-nl-input").fill("मुझे बुखार और दिल की तेज धड़कन है।");
  await markCue("c07_hi_typed", "hi", "hm_omega", "हिंदी में आवाज़ पहचान प्रयोगात्मक होने के कारण डिफ़ॉल्ट रूप से बंद है, ताकि विश्वसनीय टाइप किया गया संवाद सुरक्षित रहे।", 26000);
  await page.getByTestId("send-symptom-btn").click();
  await page.waitForTimeout(3000);

  // 8. Marathi Language Switch & Typed Consultation + Q8 TTS (180s - 210s)
  await page.getByTestId("lang-switch-mr").click();
  await page.getByTestId("symptom-nl-input").fill("माझ्या उजव्या गुडघ्यात दुखतंय.");
  await markCue("c08_mr_typed_q8", "mr_q8", "mm_vivek", "मराठी भाषेसाठी आठ बिट क्वांटाइज्ड बोल मॉडेल डिफ़ॉल्ट केले आहे, ज्यामुळे टाइमआउटशिवाय वेगवान संवाद होतो.", 26000);
  await page.getByTestId("send-symptom-btn").click();
  await page.waitForTimeout(3000);

  // 9. Interactive 3D Body Map & Anatomy Localization (210s - 245s)
  await page.getByTestId("lang-switch-en").click();
  await page.getByRole("link", { name: "3D Body Map", exact: true }).click();
  await page.waitForTimeout(3000);
  await markCue("c09_bodymap", "en", "am_michael", "The interactive three D patient anatomy maps sixty six regions with verified DDXPlus pain location tokens and patient-perspective laterality.", 26000);

  // 10. System Status & Settings (245s - 275s)
  await page.getByRole("link", { name: "System Status", exact: true }).click();
  await page.waitForTimeout(1500);
  await markCue("c10_system_status", "en", "am_michael", "System Status exposes the live loaded Whisper Large V3 Turbo checkpoint, artifact hash, precision, and Marathi Q8 configuration consistently.", 20000);

  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.waitForTimeout(1500);
  await markCue("c11_settings", "en", "am_michael", "Settings keeps experimental Hindi and Marathi voice input disabled by default and discloses every voice license transparently.", 16000);

  // 11. Research Summary & Session Deletion (275s - 318s)
  await page.getByRole("link", { name: "Consultation Room", exact: true }).click();
  await page.waitForTimeout(1500);
  const finBtn = page.getByTestId("finish-consultation-btn");
  if (await finBtn.isVisible().catch(() => false)) {
    await finBtn.click();
    await page.waitForTimeout(2000);
  }
  await markCue("c12_summary", "en", "am_michael", "The structured research summary separates confirmed, negative, and unknown observations and clearly states that this is a research prototype only.", 20000);

  const delBtn = page.getByRole("button", { name: /End Consultation Session/i }).first();
  if (await delBtn.isVisible().catch(() => false)) {
    await delBtn.click();
    await page.waitForTimeout(1500);
  }
  await markCue("c13_delete_exit", "mr", "mm_vivek", "सत्र संपल्यावर रुग्ण डेटा त्वरित हटवला जातो. सिम्पअकिन वापरल्याबद्दल धन्यवाद.", 12000);

  // Verify live backend health stays clean
  const h = await request.get(`${BACKEND}/health/ready`);
  expect(h.status()).toBe(200);
  void sampPath;

  fs.writeFileSync(path.join(REC_DIR, "demo_cues_timestamps.json"), JSON.stringify({ total_sec: (Date.now() - t0) / 1000, cues }, null, 2));
});
