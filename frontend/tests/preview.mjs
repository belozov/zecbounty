import { mkdirSync } from "node:fs";
mkdirSync("test-results", { recursive: true });
import { chromium } from "@playwright/test";
const browser = await chromium.launch({ channel: "chrome", headless: true });
const p = await browser.newPage();
p.on("pageerror", (e) => console.error(e.message));
p.on("console", (e) => {
  if (e.type() === "error") console.log(e.text());
});
for (const width of [1400, 390]) {
  await p.setViewportSize({ width, height: 880 });
  await p.goto("http://localhost:3010" + (process.argv[2] || "/"), {
    waitUntil: "networkidle",
    timeout: 45000,
  });
  await p.locator("header").waitFor();
  if (!process.argv[2]) await p.locator(".row").first().waitFor();
  console.log((await p.locator("body").innerText()).slice(0, 270));
  await p.screenshot({ path: "test-results/zb-" + width + ".png" });
}
await browser.close();
