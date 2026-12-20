import { test, expect, Page } from "@playwright/test";
import jsQR from "jsqr";
import { PNG } from "pngjs";
const click = async (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).click();
test("proposal through paid reward in four separate sessions", async ({
  browser,
  baseURL,
}) => {
  const pages: Page[] = [];
  for (const name of ["Amina K.", "Daniyar T.", "Mira S.", "Arman B."]) {
    const p = await browser.newPage({ baseURL });
    pages.push(p);
    p.on("pageerror", (e) => console.error(e.message));
    p.on("response", (r) => {
      if (r.status() >= 400)
        console.log("Unexpected response", r.status(), r.url());
    });
    await p.goto("/");
    await expect(p.locator(".mode")).toHaveText("Simulation");
    if (pages.length > 1) {
      await click(p, "Account");
      await p.locator("dialog .account").filter({ hasText: name }).click();
      await expect(p.locator(".identity")).toContainText(name);
    }
  }
  const [a, b, c, d] = pages;
  await a.getByText("Propose a bounty", { exact: true }).click();
  await click(a, "Use KZT example");
  await click(a, "Preview proposal");
  await click(a, "Publish for vote");
  await expect(a.getByText("Fund proposal", { exact: true })).toBeVisible();
  const path = a.url();
  await click(a, "Fund proposal");
  await expect(a.getByText(/Vote recorded/)).toBeVisible();
  await b.goto(path);
  await click(b, "Fund proposal");
  await expect(b.getByText("Contribute", { exact: true })).toBeVisible();
  for (const n of ["0.01", "0.02"]) {
    await click(a, "Contribute");
    await a.getByLabel("Amount (TAZ)").fill(n);
    await click(a, "Create invoice");
    const png = PNG.sync.read(
      await a.locator('dialog svg[height="185"]').screenshot(),
    );
    const decoded = jsQR(
      new Uint8ClampedArray(png.data),
      png.width,
      png.height,
    );
    expect(decoded?.data).toContain("?amount=" + n);
    await click(a, "Simulate confirmed payment");
    await expect(a.locator("dialog")).toHaveCount(0);
  }
  await d.goto(path);
  await click(d, "Apply for bounty");
  await expect(
    d.getByText("Application submitted", { exact: true }),
  ).toBeVisible();
  await c.goto(path);
  await click(c, "Assign Arman B.");
  await click(d, "Submit work");
  await click(a, "Verify with AI · 0.001 TAZ");
  await click(a, "Confirm preview · 0.001 TAZ");
  await click(a, "Simulate confirmed payment");
  await expect(a.getByText("discrepancy", { exact: true })).toBeVisible();
  await a.reload();
  await expect(a.getByText("discrepancy", { exact: true })).toBeVisible();
  await expect(a.locator(".money")).toContainText("0.03 / 0.03");
  await click(a, "Request changes");
  await click(b, "Request changes");
  await expect(d.locator("section .status").first()).toHaveText(
    "Changes requested",
  );
  await click(d, "Simulate updated commit");
  await expect(d.getByText(/Outdated version/)).toBeVisible();
  await click(d, "Submit work");
  await expect(a.getByText(/Outdated report/)).toBeVisible();
  await click(a, "Accept work");
  await click(b, "Accept work");
  await click(c, "Prepare payout");
  await click(c, "Simulate signed transfer");
  await expect(c.getByText(/Paid · 0.03 TAZ verified/)).toBeVisible();
  await c.setViewportSize({ width: 390, height: 844 });
  expect(
    await c.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  for (const p of pages) await p.close();
});

test("the saved AI review is free and shows verified evidence", async ({
  page,
}) => {
  const external: string[] = [];
  page.on("request", (r) => {
    if (
      new URL(r.url()).hostname.endsWith("overpay.com") ||
      r.url().includes("/review-invoice")
    )
      external.push(r.url());
  });
  await page.goto("/");
  await page.getByRole("link", { name: "AI review example" }).click();
  await expect(
    page.getByRole("heading", { name: "ZEC transfer preview in KZT" }),
  ).toBeVisible();
  await expect(
    page.getByText("needs manual check", { exact: true }),
  ).toHaveCount(2);
  await expect(page.getByText("supported", { exact: true })).toBeVisible();
  await expect(page.locator("output")).toHaveText("10,000 KZT · Demo FX");
  await page.getByLabel("Amount in ZEC").fill("0.5");
  await expect(page.locator("output")).toHaveText("20,000 KZT · Demo FX");
  await page.getByRole("checkbox", { name: "Rate unavailable" }).check();
  await expect(page.locator("output")).toHaveText("Rate unavailable");
  await expect(page.getByLabel("Amount in ZEC")).toHaveValue("0.5");
  await page.getByText("Inspect transfer.html").click();
  await expect(page.locator("details pre")).toContainText(
    "const label = rate.source",
  );
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.reload();
  await expect(page.getByText("$0.000998", { exact: true })).toBeVisible();
  expect(external).toEqual([]);
});
