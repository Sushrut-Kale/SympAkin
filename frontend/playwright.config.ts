import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 240_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [
    ["list"],
    ["json", { outputFile: "../artifacts/frontend_v6_0_a/tests/playwright_results.json" }],
  ],
  use: {
    baseURL: process.env.SYMPAKIN_E2E_URL || "http://127.0.0.1:5173",
    headless: true,
    launchOptions: {
      args: [
        "--use-gl=angle",
        "--use-angle=swiftshader",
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
