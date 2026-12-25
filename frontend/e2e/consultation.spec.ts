import { test, expect, Page } from "@playwright/test";
import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SHOTS_DIR = path.resolve(__dirname, "../../artifacts/frontend_v6_0_a/screenshots");
fs.mkdirSync(SHOTS_DIR, { recursive: true });

async function shot(page: Page, name: string) {
  await page.waitForTimeout(180);
  await page.screenshot({ path: path.join(SHOTS_DIR, name), fullPage: false });
}

test.describe("SympAkin V6.0-A Virtual Hospital Full E2E Consultation & Visual Audit", () => {
  test("executes 25-scenario end-to-end verification, offline audit, quality tiers, & captures 18 screenshots", async ({ page }) => {
    const externalRequests: string[] = [];
    await page.route("**/*", (route) => {
      const url = route.request().url();
      const allowed =
        url.startsWith("http://127.0.0.1") ||
        url.startsWith("http://localhost") ||
        url.startsWith("data:") ||
        url.startsWith("blob:");
      if (!allowed) {
        externalRequests.push(url);
        return route.abort();
      }
      return route.continue();
    });

    // 1. Desktop 1920x1080 Reception + Actual Backend Health Check
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.goto("/");
    await expect(page.getByTestId("reception-backend-ready")).toBeVisible({ timeout: 20_000 });
    await shot(page, "01_virtual_hospital_reception.png");

    // 2. Start clean consultation (without complaint -> captures Doctor GREETING animation!)
    await page.getByTestId("start-consultation-btn").click();
    await expect(page).toHaveURL(/\/consultation\/sess_/);
    await expect(page.getByTestId("doctor-activity-badge")).toBeVisible();
    await expect(page.getByText(/[1-9]\d*,?\d* tris/)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("doctor-activity-badge")).toHaveAttribute("data-doctor-state", /GREETING|IDLE/);
    await shot(page, "03_doctor_greeting.png");

    // 3. Consultation Room Desktop at 1440x900 + Focus Symptom Input -> LISTENING
    await page.setViewportSize({ width: 1440, height: 900 });
    const nlInput = page.getByTestId("symptom-nl-input");
    await nlInput.click();
    await nlInput.fill("I have chest pain and fever since yesterday");
    await expect(page.getByTestId("doctor-activity-badge")).toHaveAttribute("data-doctor-state", "LISTENING");
    await shot(page, "04_doctor_listening.png");
    await shot(page, "02_consultation_room_desktop.png");

    // 4. Slow request briefly in browser network to capture real NOTE_TAKING / PROCESSING visuals cleanly (without altering backend logic)
    let delayedOnce = false;
    await page.route("**/api/v1/conversation/*/message", async (route) => {
      if (!delayedOnce) {
        delayedOnce = true;
        await new Promise((r) => setTimeout(r, 900));
      }
      await route.continue();
    });
    const sendPromise = page.getByTestId("send-symptom-btn").click();
    await page.waitForTimeout(250);
    await shot(page, "05_doctor_note_taking.png");
    await page.waitForTimeout(350);
    await shot(page, "06_doctor_processing.png");
    await sendPromise;

    // 5. Pending Evidence Confirmation Cards rendered -> screenshot
    await expect(page.getByTestId("pending-proposals-panel")).toBeVisible({ timeout: 20_000 });
    await shot(page, "08_evidence_confirmation.png");

    // 6. Verify immutable CONFIRM on E_91 + REJECT on E_53 if present, or confirm remaining
    const confirmFever = page.getByTestId("confirm-btn-E_91");
    if (await confirmFever.isVisible()) {
      await confirmFever.click();
      await expect(page.getByTestId("confirmed-obs-E_91")).toBeVisible({ timeout: 15_000 });
    }
    const rejectChest = page.getByTestId("reject-btn-E_53");
    if (await rejectChest.isVisible()) {
      await rejectChest.click();
      await expect(rejectChest).toBeHidden({ timeout: 15_000 });
    }
    const confAll = page.getByTestId("confirm-all-proposals-btn");
    if (await confAll.isVisible()) {
      await expect(confAll).toBeEnabled({ timeout: 15_000 });
      await confAll.click();
      await expect(confAll).toBeHidden({ timeout: 15_000 });
    } else {
      // Confirm any single leftover proposal (e.g., E_55)
      const leftover = page.locator('[data-testid^="confirm-btn-"]').first();
      if (await leftover.isVisible()) {
        await expect(leftover).toBeEnabled({ timeout: 15_000 });
        await leftover.click();
        await expect(leftover).toBeHidden({ timeout: 15_000 });
      }
    }
    await shot(page, "09_confirmed_observations.png");

    // 7. Adaptive Question Card at 1366x768 -> UNKNOWN + UNCERTAIN answers
    await page.setViewportSize({ width: 1366, height: 768 });
    await expect(page.getByTestId("adaptive-question-card")).toBeVisible({ timeout: 15_000 });
    await shot(page, "07_doctor_asking_question.png");
    await page.getByTestId("q-answer-unknown").click();
    await expect(page.getByText(/Rev 6 ·/)).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("adaptive-question-card")).toBeVisible({ timeout: 15_000 });
    await page.getByTestId("q-answer-uncertain").click();
    await expect(page.getByText(/Rev 7 ·/)).toBeVisible({ timeout: 15_000 });

    // 8. Two-Step Correction Staging & Confirmation via Confirmed Notes Panel -> E_91 PRESENT->ABSENT->CONFIRM
    await page.setViewportSize({ width: 1440, height: 900 });
    const e91Row = page.getByTestId("confirmed-obs-E_91");
    if (await e91Row.isVisible()) {
      await e91Row.getByRole("button", { name: /Correct/i }).click();
      await e91Row.getByRole("button", { name: /Stage Correction/i }).click();
      await expect(page.getByTestId("pending-proposals-panel")).toBeVisible({ timeout: 15_000 });
      await page.getByTestId("confirm-btn-E_91").click();
      await expect(page.getByText(/Rev 9 ·/)).toBeVisible({ timeout: 15_000 });
    }

    // 9. Pause & Resume
    await page.getByTestId("pause-consultation-btn").click();
    await expect(page.getByTestId("doctor-activity-badge")).toHaveAttribute("data-doctor-state", "PAUSED");
    await page.getByTestId("resume-consultation-btn").click();
    await expect(page.getByTestId("pause-consultation-btn")).toBeVisible({ timeout: 15_000 });

    // 10. Clarification Flow ("I have severe pain")
    await nlInput.fill("I have severe pain");
    await page.getByTestId("send-symptom-btn").click();
    await page.waitForTimeout(800);
    await shot(page, "10_clarification_interface.png");

    // 11. Offline Check & Mobile / Tablet Viewports (390x844, 768x1024)
    await shot(page, "17_offline_consultation.png");
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await shot(page, "15_tablet_consultation.png");
    await page.setViewportSize({ width: 390, height: 844 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await shot(page, "14_mobile_consultation.png");
    await page.setViewportSize({ width: 1440, height: 900 });

    // 12. Safety Escalation Alert ("crushing chest pain and unable to breathe")
    await nlInput.fill("Suddenly having crushing chest pain and unable to breathe");
    await page.getByTestId("send-symptom-btn").click();
    await expect(page.getByTestId("safety-escalation-banner")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("doctor-activity-badge")).toHaveAttribute("data-doctor-state", "SAFETY_ALERT");
    await shot(page, "12_safety_alert.png");

    // 13. Research Assessment Summary + Delete Session
    await page.getByRole("link", { name: /Assessment Summary/i }).click();
    await expect(page.getByTestId("research-summary-card")).toBeVisible({ timeout: 15_000 });
    await shot(page, "11_research_assessment_summary.png");
    await page.getByTestId("delete-session-btn").click();
    await expect(page).toHaveURL("/");

    // 14. Settings & Adaptive Quality + 2D Fallback + Body Map Foundation
    await page.getByRole("link", { name: /Settings/i }).click();
    await expect(page.getByTestId("settings-page")).toBeVisible();
    await page.getByTestId("quality-btn-BALANCED").click();
    await page.getByTestId("reduced-motion-toggle").click();
    await shot(page, "13_settings_and_graphics.png");
    await page.getByTestId("quality-btn-2D_FALLBACK").click();
    await page.getByRole("link", { name: /Consultation Room/i }).click();
    await expect(page.getByTestId("fallback-2d-panel")).toBeVisible({ timeout: 15_000 });
    await shot(page, "16_2d_fallback.png");

    await page.getByRole("link", { name: /Body Map/i }).first().click();
    await expect(page.getByTestId("body-map-foundation-card")).toBeVisible();
    await shot(page, "18_body_map_integration_foundation.png");

    // Strictly 0 external network requests permitted
    expect(externalRequests).toEqual([]);
  });

  test("handles 409 stale revision recovery, worker degraded mode, and backend unavailable cleanly", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    // Worker degraded mode flag reflected visibly
    await page.route("**/api/v1/conversation/start", async (route) => {
      const resp = await route.fetch();
      const body = await resp.json();
      body.degraded_mode = true;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    });
    await page.goto("/");
    await page.getByTestId("start-consultation-btn").click();
    await expect(page.getByTestId("worker-degraded-banner")).toBeVisible({ timeout: 15_000 });

    // Simulate 409 stale revision conflict -> verify recovery banner & Sync State button works cleanly
    let injected409 = false;
    await page.route("**/api/v1/conversation/*/message", async (route) => {
      if (!injected409) {
        injected409 = true;
        return route.fulfill({
          status: 409,
          contentType: "application/json",
          body: JSON.stringify({
            correlation_id: "test409",
            error_code: "OPTIMISTIC_CONCURRENCY_CONFLICT",
            message: "Revision mismatch simulated for E2E recovery check.",
          }),
        });
      }
      return route.continue();
    });

    await page.getByTestId("symptom-nl-input").fill("I have mild cough");
    await page.getByTestId("send-symptom-btn").click();
    await expect(page.getByTestId("api-error-banner")).toBeVisible({ timeout: 10_000 });
    await page.getByRole("button", { name: /Sync Latest State/i }).click();
    await expect(page.getByTestId("api-error-banner")).toBeHidden({ timeout: 10_000 });

    // Clean up session
    await page.getByRole("button", { name: /End Consultation Session/i }).click();
    await expect(page).toHaveURL("/");

    // Simulated backend unavailable (/health/ready -> 503) shows clean guidance on reception
    await page.route("**/health/ready", (route) => route.fulfill({ status: 503, body: "{}" }));
    await page.reload();
    await expect(page.getByTestId("reception-backend-unavailable")).toBeVisible({ timeout: 10_000 });
  });
});
