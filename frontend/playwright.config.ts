import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 360000,
  expect: { timeout: 40000 },
  use: {
    channel: process.env.PW_CHANNEL || "chrome",
    baseURL: process.env.ZB_WEB || "http://localhost:3010",
    actionTimeout: 42000,
  },
});
