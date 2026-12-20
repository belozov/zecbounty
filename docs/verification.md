# Verification record

Run date · 20 December 2026, UTC+5. Environment · local macOS, Python 3.14.6, PostgreSQL 14.18, Node.js 20.20.0, Next.js 16.5.3, Chrome with Playwright. The tests distinguish synthetic transfers from actual network activity.

| Scope | Action | Result | Observation |
| --- | --- | --- | --- |
| Native setup | Clean source copy, `make setup`, `make seed`, `make doctor` | Passed | New cluster, Alembic revision 6caa21ddaf9b and eight example tasks. The worker was intentionally absent during the clean installation check. |
| Local services | `make doctor`, `GET /api/health` | Passed | Fixture and testnet modes both checked with fresh worker heartbeats. |
| Server | `make check` | Passed | 29 pytest cases on PostgreSQL. Includes vote races, timeout, eligibility, payment replay, lost funding confirmations, stale code, failed model delivery, wallet guard and mock provider contract tests. One Starlette deprecation warning about the test client HTTP transport. |
| Frontend | ESLint, TypeScript, Next production build | Passed | Board, creation and detail routes built. |
| Desktop and mobile | Chrome fixture board at 1400 and 390 px | Passed | Loaded all eight tasks. Desktop columns become mobile cards. |
| Saved AI example | Playwright on local Chrome | Passed | Opened the example from the board, checked the two unverified quotes and one exact match, changed the amount and toggled the unavailable rate. Verified 390 px layout and free reload. |
| Browser workflow | Playwright on a separate fixture instance | Passed | Four independent browser sessions. Published a KZT task, decoded contribution QRs, funded 0.03 TAZ, purchased a 0.001 TAZ simulated report, requested changes, submitted a new commit, approved and verified a simulated reward. Detail width checked at 390 px. |
| Windows simulation | Clean copy on Windows 11 without WSL or admin rights. `scripts\win.py setup`, `check`, `seed`, `dev`, `e2e` with Python 3.13.15, Node.js 24.21.0, portable PostgreSQL 16.11, Chrome | Passed | 29 pytest cases, ruff, ESLint, TypeScript and production build. Both Playwright journeys passed, including the four-session flow to the simulated Paid state. Simulation only, no network payments or AI charges. |
| GitHub public read | Testnet adapter with no token | Passed | [zcash/zcash PR 7217](https://github.com/zcash/zcash/pull/7217) returned two included patches and zero omitted files at head bd34be5a04796d2c7cb6fbd6ad5de519257a773f. No code was run or sent to a model. |
| Docker | `docker compose config --quiet` | Passed | Simulation Compose configuration validated. The zecd wallet containers were run separately with Docker Desktop. |
| Mac testnet setup | zecd 0.11.0-rc1, Docker Desktop arm64 and zecrocks | Passed | Created four encrypted testnet accounts and two separate UFVK watchers. Confirmed lock state for running signers and local-only host ports. Verified watch-only RPC readiness and the signed-in network panel in Chrome. |
| Testnet sponsor | Valar faucet to Orchard receiver | Received | Matched the incoming 0.125 TAZ Ironwood output by transaction ID, destination and amount in the sponsor wallet. |
| Testnet invoice | Isolated application schema and actual wallet RPC | Passed | Two test users approved the proposal. Created and polled a real ZIP 321 request for 0.03 TAZ. The invoice stayed unpaid. Treasury and service addresses were attributed to different accounts. No funds were sent. |
| Zcash reward | Fund a live bounty and confirm an externally signed reward | Pending | The team must still make and verify both transfers. A faucet receipt is separate from a contribution. |
| Overpay API | Check account and analyze the bundled KZT example | Passed | Authenticated. Two upstream rejections cost zero. Mistral Large delivered 3 findings for $0.000998. Re-reading the delivered order after handling an explicit null manual check required no new charge. One exact excerpt matched and two results were downgraded. The saved report is available at `/ai-review`. |
| Zcash and Overpay | Deliver a live report for a confirmed testnet service payment | Pending | A real PR and a confirmed 0.001 TAZ service invoice are still needed. The diagnostic did not use a Zcash payment. |
| Competition submission | Publish GitHub repository, record video and submit | Not run | Team-controlled step. Complete team credits and replace blocked rows with actual evidence first. |

Do not present fixture activity as proof of testnet or paid inference. For external evidence record the public PR URL and SHA, date, observed network and amount, status, model and reported cost. Keep full invoice details, credentials, raw transaction evidence, invitations and personally identifying data out of the public repository.
