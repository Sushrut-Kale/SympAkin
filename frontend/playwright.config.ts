import { defineConfig } from "@playwright/test";

const angleBackend = process.env.SYMPAKIN_GL_ANGLE || "vulkan";

export default defineConfig({
  testDir: "./e2e",
  timeout: 360_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [
    ["list"],
    ["json", { outputFile: process.env.PLAYWRIGHT_JSON_OUTPUT_NAME || "../artifacts/frontend_v6_0_c/tests/playwright_results.json" }],
  ],
  use: {
    baseURL: process.env.SYMPAKIN_E2E_URL || "http://127.0.0.1:4173",
    headless: true,
    launchOptions: {
      args: [
        "--use-gl=angle",
        `--use-angle=${angleBackend}`,
        "--enable-webgl",
        "--ignore-gpu-blocklist",
      ],
    },
    video: {
      mode: "on",
      size: { width: 1440, height: 900 },
    },
    screenshot: "only-on-failure",
  },
});
