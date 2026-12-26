import { test, expect, Page } from "@playwright/test";
import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SHOTS_DIR = path.resolve(__dirname, "../../artifacts/frontend_v6_0_b/screenshots");
fs.mkdirSync(SHOTS_DIR, { recursive: true });

async function shot(page: Page, name: string) {
  await page.waitForTimeout(260);
  await page.screenshot({ path: path.join(SHOTS_DIR, name), fullPage: false });
}

test.describe("SympAkin V6.0-B Interactive 3D Patient Anatomy & Doctor Integration E2E", () => {
  test("executes complete spatial localization workflow, offline checks, & captures visual evidence", async ({ page }) => {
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

    // 1. Start active session cleanly on Reception -> Consultation -> Open Full 3D Anatomy
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    await expect(page.getByTestId("reception-backend-ready")).toBeVisible({ timeout: 25_000 });
    await page.getByTestId("start-consultation-btn").click();
    await expect(page).toHaveURL(/\/consultation\/sess_/);
    await expect(page.getByTestId("doctor-activity-badge")).toBeVisible({ timeout: 20_000 });

    // Open Inline Body Map inside Consultation Room alongside 3D Doctor first (Screenshot #12)
    await page.getByTestId("toggle-inline-bodymap-btn").click();
    await expect(page.getByTestId("inline-consultation-bodymap")).toBeVisible({ timeout: 15_000 });
    await page.waitForFunction(() => Boolean((window as unknown as { __SYMPAKIN_ANATOMY_PERF__?: unknown }).__SYMPAKIN_ANATOMY_PERF__), null, {
      timeout: 25_000,
    });
    await shot(page, "12_anatomy_doctor_consultation_combined.png");

    // Navigate via React Router Link (preserves in-memory session & token!) to /body-map
    await page.getByTestId("open-full-bodymap-link").click();
    await expect(page).toHaveURL(/\/body-map/);
    await expect(page.getByTestId("body-map-3d-canvas")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("anatomy-layer-controls")).toBeVisible();
    await shot(page, "01_anatomy_desktop_front.png");

    // 2. Back / Posterior Camera Preset (#2) & Left/Right Lateral View (#3)
    await page.getByTestId("cam-preset-back").click();
    await page.waitForTimeout(750);
    await shot(page, "02_anatomy_back_view.png");

    await page.getByTestId("cam-preset-left").click();
    await page.waitForTimeout(750);
    await shot(page, "03_anatomy_left_right_views.png");

    await page.getByTestId("cam-preset-front").click();
    await page.waitForTimeout(700);

    // 3. Hover raycast directly on 3D canvas chest/abdomen center (#4)
    const canvas = page.locator('[data-testid="body-map-3d-canvas"] canvas');
    const box = await canvas.boundingBox();
    expect(box).toBeTruthy();
    if (box) {
      await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.36);
      await page.waitForTimeout(300);
      await shot(page, "04_anatomy_region_hover.png");

      // Click torso/chest/abdomen directly in 3D canvas -> should pick a real anatomical region!
      await page.mouse.click(box.x + box.width * 0.54, box.y + box.height * 0.68); // Left thigh/knee in viewer right!
      await page.waitForTimeout(300);
    }

    // Use keyboard/directory if knee_left wasn't exact pixel hit, ensuring deterministic knee_left + shoulder_right for audit
    const summaryDir = page.locator("details summary").first();
    await summaryDir.click();
    await page.getByTestId("region-dir-knee_left").click();
    await expect(page.getByTestId("selected-region-name")).toHaveText(/Left Knee/i);
    await shot(page, "05_anatomy_region_selected_pain.png");

    // 4. Multi-region selection (Shift + Click Left Ankle -> 2 regions selected) (#6)
    await page.getByTestId("region-dir-ankle_left").click({ modifiers: ["Shift"] });
    await expect(page.getByTestId("submit-anatomy-observation-btn")).toContainText(/2 Regions/);
    await shot(page, "06_anatomy_multi_region_selection.png");

    // Reset to single Left Knee and fill severity/duration/onset/radiation (#7)
    await page.getByTestId("region-dir-knee_left").click();
    await page.getByTestId("anatomy-symptom-select").selectOption("pain");
    await page.getByTestId("anatomy-severity-slider").fill("7");
    await page.getByTestId("anatomy-duration-select").selectOption("1-2 weeks");
    await page.getByTestId("anatomy-onset-select").selectOption("gradual");
    await page.getByTestId("anatomy-radiation-select").selectOption("lower_leg_left");
    await shot(page, "07_anatomy_severity_duration_form.png");

    // 5. Stage spatial observation -> Confirmation-First pending proposals panel (#8)
    await page.getByTestId("submit-anatomy-observation-btn").click();
    await expect(page.getByTestId("pending-proposals-panel")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("confirm-btn-E_55")).toBeVisible({ timeout: 15_000 });
    await shot(page, "08_anatomy_pending_confirmation.png");

    // 6. Confirm All -> Updates ledger with Body Map provenance + laterality + severity badges (#9)
    await page.getByTestId("confirm-all-proposals-btn").click();
    await expect(page.getByTestId("confirmed-obs-E_55")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("confirmed-obs-E_55")).toContainText("Body Map");
    await shot(page, "09_anatomy_confirmed_integration.png");

    // 7. Unsupported granular region preservation (`nail_bed_left`) (#10)
    await page.getByTestId("anatomy-region-search").fill("Nail Bed");
    await page.getByTestId("region-dir-nail_bed_left").click();
    await expect(page.getByTestId("selected-region-status")).toHaveText("UNSUPPORTED");
    await page.getByTestId("submit-anatomy-observation-btn").click();
    await expect(page.getByText(/Unsupported Phrases Recorded/i)).toBeVisible({ timeout: 15_000 });
    await shot(page, "10_anatomy_unsupported_region.png");

    // 8. Two-step correction staging on E_55 (#11)
    const corrBtn = page.locator('[data-testid="confirmed-obs-E_55"] button:has-text("Correct")');
    await corrBtn.click();
    await page.locator('[data-testid="confirmed-obs-E_55"] button:has-text("Stage Correction")').click();
    await expect(page.getByTestId("pending-proposals-panel")).toBeVisible({ timeout: 15_000 });
    await shot(page, "11_anatomy_correction_flow.png");
    await page.getByTestId("confirm-btn-E_55").click();
    await expect(page.getByTestId("pending-proposals-panel")).toBeHidden({ timeout: 15_000 });

    // 9. Licensed BodyParts3D Internal Anatomical Layers (#17 skeletal, #18 muscular, #19 organs)
    await summaryDir.click(); // Collapse accordion cleanly for full viewport
    await page.getByTestId("layer-toggle-skeletal").click();
    await page.waitForTimeout(800);
    await shot(page, "17_anatomy_skeletal_layer.png");

    await page.getByTestId("layer-toggle-skeletal").click();
    await page.getByTestId("layer-toggle-muscular").click();
    await page.waitForTimeout(800);
    await shot(page, "18_anatomy_muscular_layer.png");

    await page.getByTestId("layer-toggle-muscular").click();
    await page.getByTestId("layer-toggle-organs").click();
    await page.waitForTimeout(800);
    await shot(page, "19_anatomy_organs_layer.png");
    await page.getByTestId("layer-toggle-organs").click();

    // 10. 2D Fallback Mode (#13)
    await page.getByTestId("toggle-2d-fallback-btn").click();
    await expect(page.getByTestId("anatomy-2d-fallback")).toBeVisible();
    await shot(page, "13_anatomy_2d_fallback_mode.png");
    await page.getByTestId("toggle-2d-fallback-btn").click();

    // 11. Tablet (768x1024) & Mobile (390x844) Responsive Layouts (#14, #15)
    await page.setViewportSize({ width: 768, height: 1024 });
    await shot(page, "14_anatomy_tablet_layout.png");

    await page.setViewportSize({ width: 390, height: 844 });
    await shot(page, "15_anatomy_mobile_layout.png");

    // 12. Return to Consultation -> Finish -> Assessment Research Summary with Body Map attribution (#16)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByTestId("return-consultation-link").click();
    await expect(page).toHaveURL(/\/consultation\/sess_/);
    await page.getByTestId("finish-consultation-btn").click();
    await expect(page).toHaveURL(/\/assessment\/sess_/);
    await expect(page.getByTestId("research-summary-card")).toBeVisible({ timeout: 20_000 });
    await shot(page, "16_anatomy_research_summary.png");

    expect(externalRequests).toEqual([]);
  });
});
