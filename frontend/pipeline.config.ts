import { defineConfig } from "@playwright/test";
// 1920x1080 recording for the Remotion demo pipeline (video-pipeline/run.ps1).
export default defineConfig({
  testDir: "./video",
  testMatch: "pipeline.spec.ts",
  workers: 1,
  timeout: 900000,
  expect: { timeout: 40000 },
  outputDir: "./video-output/pipeline",
  use: {
    channel: process.env.PW_CHANNEL || "chrome",
    baseURL: process.env.ZB_WEB || "http://localhost:3010",
    actionTimeout: 42000,
  },
});
