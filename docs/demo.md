# Walkthrough · 2 minutes 50 seconds

Use separate browser profiles for A, B, C and D or switch the account in the header in simulation. Refresh another session if a change has not appeared yet. Record a real testnet run separately and label any video cuts that skip confirmation waits.

| Time | Person | Action and evidence |
| --- | --- | --- |
| 0:00–0:20 | Amina (A) | **Propose a bounty → Use KZT example → Preview proposal → Publish for vote**. Show the three requirements for converting 0.25 ZEC to 10,000 KZT at a sample rate. In testnet enter the actual public repository and terms manually. |
| 0:20–0:45 | A and Daniyar (B) | Both choose **Fund proposal**. A creates two contribution invoices, 0.01 and 0.02 TAZ. In simulation click **Simulate confirmed payment** each time. In testnet send from the separate sponsor wallet and wait for actual confirmations. |
| 0:45–1:05 | Arman (D), Mira (C), D | D applies. C assigns D. D submits v1. Show the frozen GitHub commit and payout beneficiary before submitting. |
| 1:05–1:45 | A | Choose **Verify with AI**. Inspect the payload. Confirm the 0.001 TAZ invoice, pay it and inspect the resulting report and order reference. The reward remains 0.03 TAZ. Confirm C2 manually in the code. |
| 1:45–2:15 | A, B, D | Both reviewers request changes. D updates the same PR with v2. In simulation use **Simulate updated commit**. Submit again with the same address. Show old evidence and the empty new round. A and B verify the timestamp and select **Accept work**. |
| 2:15–2:50 | C | **Prepare payout**. Check version, destination, amount and spendable balance. Simulate the external transfer or sign it in the actual testnet wallet. Record the real transaction ID only after sending. Show the verified outcome and activity. |

### Example PR files

Start with a public repository owned by the team. On a feature branch add [v1](../fixtures/v1/transfer.html) as `transfer.html`. Push that branch and open a PR against the repository's main branch. After the first council review replace the same file with [v2](../fixtures/v2/transfer.html) and push a second commit. Do not merge during the demonstration. Both pages work as standalone HTML files. The demo rate is fixed. Test the unavailable-rate toggle and confirm the number input is preserved.

The first version omits the last update time. A real model may disagree or miss it. Show the actual report and the reviewers' own decision. The public submission repository and commit identify ZecBounty itself, separately from this PR.

### Before submitting

Follow the [event FAQ](https://buildz.cash/#faqs). Supply actual team names and individual contributions in the README. Verify access from a clean account. Exclude secrets, invites and personal contacts. Record a narrated screen demo of up to three minutes, post it in the [submission topic](https://t.me/zcashkz/595) and copy the link to that post. Use the [submission form](https://buildz.cash/submit) for Category IV and separately for the challenge as described in the FAQ, with the same project repository, commit and video. Check that both entries were acknowledged. The event deadline is December 20, 2026 at 23:59 UTC+5.
