# ZecBounty

**Zcash Build Weekend Kazakhstan 2026** · [IV — Governance & Coordination](https://buildz.cash/category/governance-coordination) · [Overpay — Open for Business](https://buildz.cash/challenge/overpay)

ZecBounty helps an open-source community decide which feature to fund, inspect a particular GitHub commit and authorize the agreed reward. Any participant can sponsor a shared AI review. The buyer pays the service separately so the developer keeps the full reward.

**[Live demo](https://zecbounty-demo.onrender.com/)** · **[Download release v0.1.0](https://github.com/belozov/zecbounty/releases/tag/v0.1.0)**

The hosted demo runs the full workflow with sample data. Payments and new AI reviews are simulated. The first load may take a minute if the service has been idle.

**Run locally** — `make setup`, `make seed`, `make dev`. Open [the board](http://localhost:3010). No wallet, API token or paid subscription is needed for the default simulation.

## 1. Team

**Team ZecBounty** · repository [belozov/zecbounty](https://github.com/belozov/zecbounty). Responsibilities follow the team plan's four roles. The four names inside the simulation (Amina, Daniyar, Mira, Arman) are fictional demo accounts, not team members.

| Role | Member | Responsibility in ZecBounty |
| --- | --- | --- |
| A · Zcash | Issabek Suleimenov ([@exizzxc](https://github.com/exizzxc)) | zecd testnet setup, watch-only treasury and service wallets, faucet receipt, ZIP 321 invoices, treasurer signing outside the app. |
| B · Data and governance | Kalzhigit Sultan | PostgreSQL schema and migrations, voting rounds, idempotent payment and payout reconciliation, concurrency tests. |
| C · Integrations | Yerulan Arman | GitHub PR snapshots and version checks, Overpay inference orders, evidence validation of AI findings. |
| D · Build and submission | Zhumirov Bekzat ([@belozov](https://github.com/belozov)) | Repository, interface walkthrough, Windows and Linux setup, demo video and submission. |

## 2. Project description

A bounty can specify a clear deliverable, yet the people funding it may not know what changed or which code was approved. ZecBounty gives them a fixed agreement and a history of decisions.

1. Publish criteria, deadlines, reward and three eligible council members. Two votes open funding.
2. Collect contributions. The treasurer assigns an eligible applicant when the target is met.
3. Review the developer's public PR. Buy a report if useful. The model compares the selected patches with each criterion and proposes manual checks.
4. Request changes or accept the exact commit by two votes. Changing the commit invalidates prior approval before payout preparation.
5. A treasurer manually signs in an external wallet. The application verifies the outgoing transaction.

**Development disclosure.** The team chose the category, challenge and product direction. OpenAI Codex helped prepare the brief and generated the implementation, interface illustrations, test fixtures, automated tests and documentation in this workspace. Anthropic Claude later verified the clean setup on Linux and Windows, added the native Windows runner (`scripts/win.py`), the Linux wallet script (`scripts/zec_linux.py`) and the captioned demo recording (`frontend/video`). A prior requirements document preceded this implementation. Team members should add their own validated changes and details of any other prior work. The inference feature in the product is a separate integration with Overpay.

**Dependencies and attribution.** Next.js, React, Tailwind CSS, FastAPI, SQLAlchemy and Alembic use MIT licenses. PostgreSQL uses the PostgreSQL License. Psycopg is LGPL licensed. The interface uses Lucide under its ISC terms, Inter and Space Grotesk under the SIL Open Font License, and qrcode.react under ISC with its bundled notices. See the installed package licenses, [JS lockfile](frontend/package-lock.json) and [Python pins](requirements.txt). The sample PR is original demo material. A public Zcash pull request was read for a connectivity check and is not bundled.

## 3. Zcash integration

| Flow | Network action in testnet mode | Example |
| --- | --- | --- |
| Fund the bounty | Sponsor sends to a unique Orchard address in the treasury | 0.01 + 0.02 TAZ |
| Sponsor a review | Buyer pays the separate service account | 0.001 TAZ |
| Reward the developer | Human treasurer sends to the fixed Orchard address | 0.03 TAZ plus separate fee reserve |

The API reads [zecd](https://zecd.org/quickstart.html) over local RPC, generates [ZIP 321](https://zips.z.cash/zip-0321) requests and polls received amounts. The browser renders QR codes locally. A service payment can create a metered [Overpay inference order](https://overpay.com/docs/services/inference) paid from operator credits. TAZ are test coins with no revenue value.

**Trust and privacy.** Public visitors see task terms, aggregate funding, PR versions, final counts and activity. Other members cannot retrieve private invoices or individual votes. Small councils and public comments can still reveal preferences. The operator can read database records, including votes, addresses and invoices. A viewing key reveals wallet history. The treasurer holds signing authority outside the application. GitHub sees API requests. Overpay and the model provider receive the approved sanitized criteria and patch excerpts. Filtering is best effort. Keep secrets out of tasks and diffs. No custom consensus rules or smart contract escrow are assumed.

## 4. Installation

Use a local macOS or Linux shell, Make, Python 3.14 with venv, Node.js 20.20 or 22 LTS with npm, PostgreSQL client and server binaries (`initdb`, `pg_ctl`) on PATH. Chrome is required only for the Playwright test. On a clean checkout run from the project root

```sh
make setup
make seed
```

Setup creates a virtual environment, installs locked dependencies, generates a mode-0600 local `.env` when missing, initializes a private PostgreSQL cluster in `.pgdata` and runs Alembic. The cluster listens on a private Unix socket. Keep the project path short and free of shell metacharacters. To use a dedicated existing PostgreSQL database, set `DATABASE_URL` to a SQLAlchemy `postgresql+psycopg` URL with schema creation rights. Re-run `make migrate` after a mode change.

**Narrated demo video** — `video-pipeline/run.ps1` voices the walkthrough with ElevenLabs, records it with Playwright at 1920×1080 and edits it in Remotion into `final_demo.mp4`. See `docs/video-pipeline.md`.

**Windows without WSL, simulation only** — from PowerShell in the project folder run `py -3.13 scripts\win.py setup`, then `.venv\Scripts\python scripts\win.py seed` and `.venv\Scripts\python scripts\win.py dev`. The script downloads portable PostgreSQL 16 binaries into `.pgsql`, runs a password-protected cluster on 127.0.0.1:55547 and replaces `make` (`check`, `e2e`, `stop`, `stop-db`). Testnet needs Linux or WSL because zecd ships only for Linux; see `scripts/zec_linux.py`.

**Docker alternative for simulation only** — run `python3 scripts/config.py` and `docker compose up --build`. The Compose stack uses its own isolated data volume. It does not load testnet or Overpay secrets. Choose one startup method at a time.

## 5. Running the project

```sh
make dev
```

Open [http://localhost:3010](http://localhost:3010). The web process proxies requests to the API on port 8010. The worker persists job state in PostgreSQL. In another terminal run `make doctor` to check the active mode, migration and worker. Use Ctrl+C or run `make stop` in another terminal to stop the app services. Run `make stop-db` to stop this project's private cluster when finished.

**Simulation** signs in as Amina on first visit. Switch accounts from the top right or use separate browser profiles. All wallet operations, PR contents and AI deliveries in this mode are examples. Synthetic QR codes use a non-wallet URI scheme. [AI review example](http://localhost:3010/ai-review) replays a saved Mistral Large report from Overpay on the bundled KZT example. Viewing it creates no order.

**Testnet** requires isolated accounts, a public PR, private operator configuration and explicit spending limits. Follow [the operator guide](docs/testnet.md). The configuration template is [.env.example](.env.example). See [инструкция на русском](docs/start.ru.md).

## 6. Testing

```sh
make check
# Keep the fixture site and worker running for this command
make e2e
```

The backend tests use the separate `zb_fixture_unit` schema. The browser test creates a new synthetic task on the running fixture board, uses four independent sessions, decodes both contribution QR codes, buys a simulated review, requests changes and verifies the final simulated payout. It refuses to proceed without the Simulation badge. Use `ZB_WEB` to target a separate local fixture instance. Set `PW_CHANNEL=chromium` if using an installed Playwright Chromium.

See the [demo script](docs/demo.md), [verification record](docs/verification.md), [architecture](docs/architecture.md) and [OpenAPI contract](docs/openapi.json). The contract includes simulation endpoints only when running in fixture mode.

## 7. Project limitations

- This is a hackathon prototype for test coins. A live testnet sponsor receipt, two watch-only accounts, an unpaid funding invoice and an Overpay diagnostic have been verified. End-to-end service payment and bounty payout remain to be tested. See the verification record for evidence and the present boundary.
- The demo uses four fixed members and an operator-controlled database. A vote can block an app action, but cannot stop the treasurer spending outside the app. GitHub, wallet signing and the application cannot be updated atomically.
- Only small public text PRs are supported. The model does not run code. Its citations are checked against supplied text, and humans still inspect the result.
- No automatic refunds or payment retries. Reconcile late, excess, ambiguous or unconfirmed transfers manually. A pending payout prevents another payout. Archived data persists locally until the operator retires the instance.
- The backend assumes a trusted local operator and a small number of simultaneous tasks. Keep RPC, the development site and the database off the public internet. Review access controls, data retention, treasury accounting and operational security before any wider deployment.
