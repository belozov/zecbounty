// Stage 1+2b: record the full simulated ZecBounty flow at 1920x1080 and log events.json.
// Each step waits until its narration clip (out/audio/manifest.json) has finished.
// Run via video-pipeline/run.ps1, or: npx playwright test -c pipeline.config.ts
import { test, expect, Locator } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const OUT = process.env.ZB_PIPE_OUT || path.resolve(__dirname, "../../video-pipeline/out");
const W = 1920; // output video size
const H = 1080;
const S = 4 / 3; // CSS viewport 1440x810 rendered at 4/3 device scale -> 1920x1080, larger readable UI
const CW = W / S;
const CH = H / S;
const GAP = 0.35; // breathing room after each phrase, seconds

type Clip = { file: string; duration: number };
type Ev = { t: number; type: "click" | "focus" | "fill"; x: number; y: number; w: number; h: number; label: string; step: string; zoom: boolean };
type StepRec = { id: string; start: number; end: number; audio: string; audioDuration: number };

test("ZecBounty pipeline recording", async ({ browser, baseURL }) => {
  test.setTimeout(15 * 60_000);
  const narration = JSON.parse(fs.readFileSync(path.resolve(OUT, "../narration.json"), "utf8"));
  const manifest: { clips: Record<string, Clip> } = JSON.parse(fs.readFileSync(path.join(OUT, "audio/manifest.json"), "utf8"));
  const context = await browser.newContext({
    baseURL, viewport: { width: CW, height: CH }, deviceScaleFactor: S, recordVideo: { dir: path.join(OUT, "raw"), size: { width: W, height: H } },
  });
  const p = await context.newPage();
  const t0 = Date.now();
  const now = () => (Date.now() - t0) / 1000;
  const events: Ev[] = [];
  const steps: StepRec[] = [];
  let current = "";
  let mouse = { x: CW / 2, y: CH / 2 };

  const btn = (name: string) => p.getByRole("button", { name, exact: true });
  const ev = (type: Ev["type"], b: { x: number; y: number; width: number; height: number }, label: string, zoom: boolean) =>
    events.push({ t: now(), type, x: (b.x + b.width / 2) * S, y: (b.y + b.height / 2) * S, w: b.width * S, h: b.height * S, label, step: current, zoom });

  async function glide(x: number, y: number) {
    const d = Math.hypot(x - mouse.x, y - mouse.y);
    await p.mouse.move(x, y, { steps: Math.max(8, Math.min(40, Math.round(d / 25))) });
    mouse = { x, y };
  }

  async function box(loc: Locator) {
    await loc.scrollIntoViewIfNeeded();
    await p.waitForTimeout(250);
    const b = await loc.boundingBox();
    if (!b) throw new Error("element has no box");
    return b;
  }

  async function click(loc: Locator, label: string, zoom = true) {
    const target = loc.first();
    const b = await box(target);
    await glide(b.x + b.width / 2, b.y + b.height / 2);
    await p.waitForTimeout(220);
    ev("click", b, label, zoom);
    await target.click();
  }

  async function fill(loc: Locator, value: string, label: string) {
    const b = await box(loc);
    await glide(b.x + b.width / 2, b.y + b.height / 2);
    ev("fill", b, label, true);
    await loc.click();
    await loc.fill("");
    await loc.pressSequentially(value, { delay: 90 });
    await expect(loc).toHaveValue(value);
  }

  async function focus(loc: Locator, label: string) {
    const b = await box(loc.first());
    ev("focus", b, label, true);
  }

  async function as(name: string) {
    await click(btn("Account"), "Account", false);
    await p.waitForTimeout(500);
    await click(p.locator("dialog .account").filter({ hasText: name }), name, false);
    await expect(p.locator(".identity")).toContainText(name);
  }

  async function step(id: string, body: () => Promise<void>) {
    const clip = manifest.clips[id];
    if (!clip) throw new Error(`no narration clip for ${id}`);
    current = id;
    const start = now();
    await body();
    const remaining = start + clip.duration + GAP - now();
    if (remaining > 0) await p.waitForTimeout(remaining * 1000);
    steps.push({ id, start, end: now(), audio: clip.file, audioDuration: clip.duration });
  }

  await p.goto("/");
  await expect(p.locator(".mode")).toHaveText("Simulation");
  await p.waitForTimeout(600);
  let bountyPath = "/";

  await step("s01", async () => {
    await focus(p.locator("main").first(), "Board");
  });
  await step("s02", async () => {
    await click(p.getByText("Propose a bounty", { exact: true }), "Propose a bounty");
    await click(btn("Use KZT example"), "Use KZT example");
  });
  await step("s03", async () => {
    await click(btn("Preview proposal"), "Preview proposal");
  });
  await step("s04", async () => {
    await click(btn("Publish for vote"), "Publish for vote");
    await expect(btn("Fund proposal")).toBeVisible();
    bountyPath = new URL(p.url()).pathname;
  });
  await step("s05", async () => {
    await click(btn("Fund proposal"), "Fund");
    await expect(p.getByText(/Vote recorded/)).toBeVisible();
  });
  await step("s06", async () => {
    await as("Daniyar T.");
    await click(btn("Fund proposal"), "Fund");
    await expect(btn("Contribute")).toBeVisible();
  });
  for (const [id, amount] of [["s07", "0.01"], ["s08", "0.02"]]) {
    await step(id, async () => {
      await click(btn("Contribute"), "Contribute");
      await fill(p.getByLabel("Amount (TAZ)"), amount, `${amount} TAZ`);
      await click(btn("Create invoice"), "Create invoice");
      const qr = p.locator("dialog .self-center svg").first();
      await qr.waitFor({ state: "visible", timeout: 8000 }).catch(() => {});
      if (await qr.isVisible()) await focus(qr, "QR code");
      await p.waitForTimeout(1600);
      await click(btn("Simulate confirmed payment"), "Simulated payment", false);
      await expect(p.locator("dialog")).toHaveCount(0);
    });
  }
  await step("s09", async () => {
    await focus(p.locator(".money").first(), "0.03 / 0.03 TAZ");
  });
  await step("s10", async () => {
    await as("Arman B.");
    await click(btn("Apply for bounty"), "Apply");
    await expect(p.getByText("Application submitted", { exact: true })).toBeVisible();
  });
  await step("s11", async () => {
    await as("Mira S.");
    await click(btn("Assign Arman B."), "Assign");
  });
  await step("s12", async () => {
    await as("Arman B.");
    await click(btn("Submit work"), "Submit work");
  });
  await step("s13", async () => {
    await as("Amina K.");
    await click(btn("Verify with AI · 0.001 TAZ"), "Verify with AI");
  });
  await step("s14", async () => {
    await focus(p.locator("dialog pre, dialog code, dialog").first(), "Sanitized preview");
    await p.waitForTimeout(1800);
    await click(btn("Confirm preview · 0.001 TAZ"), "Confirm preview");
  });
  await step("s15", async () => {
    await click(btn("Simulate confirmed payment"), "Simulated payment", false);
    await expect(p.getByText("discrepancy", { exact: true })).toBeVisible();
  });
  await step("s16", async () => {
    await focus(p.getByText("discrepancy", { exact: true }), "C2 discrepancy");
  });
  await step("s17", async () => {
    await click(btn("Request changes"), "Request changes");
    await p.waitForTimeout(700);
    await as("Daniyar T.");
    await click(btn("Request changes"), "Request changes");
  });
  await step("s18", async () => {
    await as("Arman B.");
    await click(btn("Simulate updated commit"), "New commit");
    await expect(p.getByText(/Outdated version/)).toBeVisible();
    await click(btn("Submit work"), "Resubmit");
  });
  await step("s19", async () => {
    await as("Amina K.");
    await expect(p.getByText(/Outdated report/)).toBeVisible();
    await click(btn("Accept work"), "Accept");
    await p.waitForTimeout(600);
    await as("Daniyar T.");
    await click(btn("Accept work"), "Accept");
  });
  await step("s20", async () => {
    await as("Mira S.");
    await click(btn("Prepare payout"), "Prepare payout");
    await p.waitForTimeout(1500);
    await click(btn("Simulate signed transfer"), "Signed transfer", false);
  });
  await step("s21", async () => {
    const paid = p.getByText(/Paid · 0.03 TAZ verified/);
    await expect(paid).toBeVisible();
    await focus(paid, "Paid");
  });
  await step("s22", async () => {
    await as("Daniyar T.");
    await p.goto(bountyPath);
    await focus(p.getByText(/Activity/i).first(), "Public activity");
  });
  await p.waitForTimeout(800);
  const end = now();

  const video = p.video();
  await context.close();
  if (!video) throw new Error("no video");
  await video.saveAs(path.join(OUT, "recording.webm"));
  fs.writeFileSync(
    path.join(OUT, "events.json"),
    JSON.stringify({ viewport: { width: W, height: H }, duration: end, outroAudio: manifest.clips.outro?.duration ?? 0, sourceScale: S, steps, events, narration }, null, 2),
  );
});
