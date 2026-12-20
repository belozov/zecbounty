import { defineConfig } from "@playwright/test";
// Screen recording of the simulated walkthrough. Not part of `make e2e`.
export default defineConfig({
  testDir: "./video",
  testMatch: "demo.spec.ts",
  workers: 1,
  timeout: 600000,
  expect: { timeout: 40000 },
  outputDir: "./video-output",
  use: {
    channel: process.env.PW_CHANNEL || "chrome",
    baseURL: process.env.ZB_WEB || "http://localhost:3010",
    actionTimeout: 42000,
    launchOptions: { slowMo: 120 },
  },
});
