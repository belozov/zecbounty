// Narrated-by-captions screen recording of the full simulated workflow.
// Run with the fixture site up:  npx playwright test -c video.config.ts
import { test, expect, Page } from "@playwright/test";

const pause = (p: Page, ms: number) => p.waitForTimeout(ms);
const btn = (p: Page, name: string) => p.getByRole("button", { name, exact: true });

async function caption(p: Page, who: string, text: string, ms = 2600) {
  await p.evaluate(
    ([who, text]) => {
      let el = document.getElementById("zb-caption");
      if (!el) {
        el = document.createElement("div");
        el.id = "zb-caption";
        el.setAttribute("aria-hidden", "true");
        // A manual popover lives in the browser top layer, above open <dialog> backdrops.
        el.setAttribute("popover", "manual");
        el.style.cssText =
          "position:fixed;inset:auto auto 22px 50%;margin:0;border:0;transform:translateX(-50%);" +
          "max-width:1080px;width:calc(100% - 80px);background:rgba(17,17,17,.9);color:#fff;" +
          "font:500 19px/1.4 Inter,system-ui,sans-serif;padding:12px 18px;border-radius:10px;" +
          "box-shadow:0 6px 24px rgba(0,0,0,.25);pointer-events:none;overflow:visible";
        document.body.appendChild(el);
      }
      // Re-open so the caption is stacked above any dialog opened since the last caption.
      if (el.matches(":popover-open")) el.hidePopover();
      el.showPopover();
      el.innerHTML =
        (who ? `<b style="color:#f4b728">${who}</b> · ` : "") + text +
        '<span style="float:right;opacity:.6;font-size:14px;margin-top:3px">Simulation · test coins</span>';
    },
    [who, text],
  );
  await pause(p, ms);
}

async function as(p: Page, name: string) {
  await btn(p, "Account").click();
  await pause(p, 700);
  await p.locator("dialog .account").filter({ hasText: name }).click();
  await expect(p.locator(".identity")).toContainText(name);
  await pause(p, 600);
}

async function show(p: Page, locator: ReturnType<Page["locator"]>, ms = 1800) {
  await locator.first().scrollIntoViewIfNeeded();
  await pause(p, ms);
}

test("ZecBounty demo video", async ({ browser, baseURL }) => {
  test.setTimeout(10 * 60_000);
  const size = { width: 1280, height: 720 };
  const context = await browser.newContext({
    baseURL, viewport: size, recordVideo: { dir: "video-output/raw", size },
  });
  const p = await context.newPage();
  await p.goto("/");
  await expect(p.locator(".mode")).toHaveText("Simulation");
  await caption(p, "", "ZecBounty — a community decides which work to fund, pays in shielded Zcash, and approves an exact commit before the reward is paid.", 5200);
  await caption(p, "Board", "Every task shows its state, confirmed funding versus target and the next deadline.", 3800);

  // 1. Proposal
  await caption(p, "Amina · council", "Proposes a bounty: show a KZT equivalent on a Zcash transfer form.", 2400);
  await p.getByText("Propose a bounty", { exact: true }).click();
  await btn(p, "Use KZT example").click();
  await caption(p, "Amina", "Three testable criteria, a 0.03 TAZ reward, deadlines and a fixed three-member council.", 3600);
  await btn(p, "Preview proposal").click();
  await caption(p, "Amina", "Terms are frozen on publication. Two of three council votes are needed.", 3200);
  await btn(p, "Publish for vote").click();
  await expect(btn(p, "Fund proposal")).toBeVisible();
  const path = p.url();

  // 2. Votes
  await caption(p, "Amina", "Votes Fund. The page shows turnout only — never who chose what.", 2200);
  await btn(p, "Fund proposal").click();
  await expect(p.getByText(/Vote recorded/)).toBeVisible();
  await pause(p, 1500);
  await as(p, "Daniyar T.");
  await caption(p, "Daniyar · council", "Second Fund vote closes the round immediately and opens funding.", 2400);
  await btn(p, "Fund proposal").click();
  await expect(btn(p, "Contribute")).toBeVisible();
  await pause(p, 1500);

  // 3. Funding
  for (const [n, note] of [
    ["0.01", "Each invoice has its own QR code, rendered locally. In testnet it is a ZIP 321 request to a fresh Orchard-only address."],
    ["0.02", "Only wallet-confirmed receipts count toward the target (here: simulated). Contributions never add voting power."],
  ]) {
    await btn(p, "Contribute").click();
    await p.getByLabel("Amount (TAZ)").fill(n);
    await btn(p, "Create invoice").click();
    await caption(p, "Sponsor", note, 3800);
    await btn(p, "Simulate confirmed payment").click();
    await expect(p.locator("dialog")).toHaveCount(0);
    await pause(p, 1200);
  }
  await show(p, p.locator(".money"), 600);
  await caption(p, "Funded", "0.03 / 0.03 TAZ confirmed. The bounty is open for applications.", 3000);

  // 4. Apply, assign, submit
  await as(p, "Arman B.");
  await caption(p, "Arman · developer", "Applies. He cannot sit on the council or act as treasurer for this task.", 2400);
  await btn(p, "Apply for bounty").click();
  await expect(p.getByText("Application submitted", { exact: true })).toBeVisible();
  await pause(p, 1200);
  await as(p, "Mira S.");
  await caption(p, "Mira · treasurer", "Assigns the single eligible applicant.", 2000);
  await btn(p, "Assign Arman B.").click();
  await pause(p, 1500);
  await as(p, "Arman B.");
  await caption(p, "Arman", "Submits his public GitHub PR and a shielded payout address. The exact base and head commits are frozen.", 3600);
  await btn(p, "Submit work").click();
  await pause(p, 2000);

  // 5. Paid AI review
  await as(p, "Amina K.");
  await caption(p, "Amina", "Buys one shared AI review with a separate 0.001 TAZ payment to the service wallet — the reward stays 0.03 TAZ.", 4200);
  await btn(p, "Verify with AI · 0.001 TAZ").click();
  await caption(p, "Amina", "She first inspects exactly which sanitized criteria and patch excerpts will be sent to Overpay.", 3800);
  await btn(p, "Confirm preview · 0.001 TAZ").click();
  await caption(p, "Amina", "Pays the review invoice. In testnet the confirmed payment triggers exactly one Overpay inference order; this run uses a simulated report.", 3200);
  await btn(p, "Simulate confirmed payment").click();
  const finding = p.getByText("discrepancy", { exact: true });
  await expect(finding).toBeVisible();
  await show(p, finding, 600);
  await caption(p, "AI report", "Per-criterion findings cite the file and an excerpt that is checked against the snapshot. C2: the update time is missing.", 5200);
  await caption(p, "AI report", "The model never votes or pays. Humans decide.", 2600);

  // 6. Request changes
  await caption(p, "Amina", "Requests changes.", 1600);
  await btn(p, "Request changes").click();
  await pause(p, 1200);
  await as(p, "Daniyar T.");
  await caption(p, "Daniyar", "A second Request changes closes the work review.", 2000);
  await btn(p, "Request changes").click();
  await pause(p, 1500);

  // 7. Update commit
  await as(p, "Arman B.");
  await caption(p, "Arman", "Pushes a fix to the same PR. The new head commit makes earlier approvals and the old report outdated.", 3400);
  await btn(p, "Simulate updated commit").click();
  await expect(p.getByText(/Outdated version/)).toBeVisible();
  await pause(p, 1500);
  await btn(p, "Submit work").click();
  await pause(p, 1800);

  // 8. Accept
  await as(p, "Amina K.");
  await expect(p.getByText(/Outdated report/)).toBeVisible();
  await show(p, p.getByText(/Outdated report/), 600);
  await caption(p, "Amina", "The old report stays visible, tied to its original commit. The new round starts with zero votes.", 3800);
  await caption(p, "Amina", "She checks the timestamp manually and accepts this exact commit.", 2400);
  await btn(p, "Accept work").click();
  await pause(p, 1200);
  await as(p, "Daniyar T.");
  await caption(p, "Daniyar", "Second Accept authorizes the payout for this commit only.", 2200);
  await btn(p, "Accept work").click();
  await pause(p, 1500);

  // 9. Payout
  await as(p, "Mira S.");
  await caption(p, "Mira · treasurer", "Prepares the payout: fixed beneficiary, exact amount, accepted commit and spendable balance are rechecked.", 3600);
  await btn(p, "Prepare payout").click();
  await caption(p, "Mira", "She signs the transfer in her own wallet, outside ZecBounty. The site holds no signing key.", 3800);
  await btn(p, "Simulate signed transfer").click();
  const paid = p.getByText(/Paid · 0.03 TAZ verified/);
  await expect(paid).toBeVisible();
  await show(p, paid, 600);
  await caption(p, "Paid", "In testnet the treasury wallet history must show the exact outgoing payment before the task becomes Paid.", 4200);

  // 10. Public view
  await as(p, "Daniyar T.");
  await p.goto(path);
  await show(p, p.getByText(/Activity/i), 600);
  await caption(p, "Public record", "Both rounds remain in the timeline with aggregate results — no individual ballots or addresses.", 4200);
  await p.goto("/");
  await caption(p, "", "ZecBounty · Track IV Governance & Coordination · Overpay Open for Business. Testnet: zecd watch-only wallets, ZIP 321, real Overpay inference.", 5200);
  await pause(p, 1500);
  const video = p.video();
  await context.close();
  if (video) await video.saveAs("video-output/ZecBounty-demo.webm");
});
