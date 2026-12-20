# Operator guide · Zcash Testnet and Overpay

This is a manual, opt-in test. The default configuration never spends Overpay credits. Mainnet is disabled. Use the native setup for live integrations. The provided Compose deployment always runs in simulation.

## Prepare the operators

Mac operators can follow the [Russian walkthrough for Docker Desktop](zcash-mac.ru.md). It uses zecd 0.11.0-rc1 with the public testnet light server, with the website running natively. Keep spending operations in the operator's own terminal. ZecBounty accepts the `orchard` and `ironwood` pool labels for the same approved single-receiver Orchard address, as described in [the history reference](https://zecd.org/rpc/wallet-history.html).

1. Install a current testnet-compatible [zecd](https://zecd.org/quickstart.html) and chain backend. Check the installed RPC reference against [the method index](https://zecd.org/rpc/method-index.html). The code is written for the watch-only wallet RPC interface with Orchard support. The Mac run used zecd 0.11.0-rc1 from GHCR with the zecrocks testnet backend. See [verification](verification.md) for live checks.
2. Use a separate sponsor wallet, community treasury, AI service account and beneficiary. Operators control their own signing wallets. Keep seed phrases and private keys off the web server, screen recordings and command history. Never send keys to a coding assistant.
3. Set up **two watch-only wallets** from independent testnet viewing keys using the wallet's own documented UFVK import flow. Keep local daemon directories outside the repository. Bind RPC only to loopback. Use separate ports, for example 18232 and 18233. Keep the default cookie authentication or put each wallet's RPC `user:password` in its own mode-0600 file. ZecBounty reads the current cookie at request time. Secure these files as sensitive data.
4. On the treasury watch wallet generate an initial address using [getnewaddress](https://zecd.org/rpc/wallet-addresses.html) with an empty label and receiver type `orchard`. This lets the read-only readiness check compare ownership across accounts without creating addresses. Fund the treasury fee reserve separately from any task. Generate an independent, single-receiver Orchard testnet address for the developer. Keep the same address for the corrected submission.
5. The [Valar faucet](https://faucet.testnet.valargroup.dev/) can supply test coins subject to availability and [rate limits](https://github.com/valargroup/valar-testnet-faucet). The sponsor needs at least 0.031 TAZ plus fees for this example. The treasurer needs an additional fee reserve. Wait until both watch wallets have caught up with their testnet chain and the sender has spendable notes.

## Configure the local operator

After `make setup`, keep the generated database URL, session secret and local web origin. Stop the previous app processes before changing mode. Edit the existing root `.env` locally. Assign absolute paths in place of the example paths. Do not commit this file.

```dotenv
APP_MODE=testnet
ZCASH_NETWORK=testnet
TREASURY_RPC_URL=http://127.0.0.1:18232
TREASURY_RPC_FILE=/absolute/path/to/treasury-view/.cookie
SERVICE_RPC_URL=http://127.0.0.1:18233
SERVICE_RPC_FILE=/absolute/path/to/service-view/.cookie
MIN_CONFIRMATIONS=1
FEE_RESERVE_ZAT=30000
REVIEW_PRICE_ZAT=100000
ENABLE_PAID_INFERENCE=false
OVERPAY_MAX_CENTS_PER_ORDER=5
OVERPAY_MAX_ORDERS=3
```

The network, sync height, private-key-disabled flags and account separation must pass before invoices are usable. Verify an incoming payment in [the wallet](https://zecd.org/rpc/wallet-balances.html). The demo threshold is one confirmation. A recently received note can require more confirmations before it is spendable. Check real fees and adjust the reserve before preparing a transfer. The integration currently requires Orchard-only `utest1` addresses. If your wallet does not support them, do not try to bypass validation.

## Connect GitHub and Overpay

- Follow [the sample PR instructions](demo.md). A real public PR in a matching public repository is required. No GitHub token is necessary for modest public use. If API quotas are too low, set `GITHUB_TOKEN` locally to a read-only public-repository token through [GitHub developer settings](https://github.com/settings/personal-access-tokens).
- Visit [Overpay's event page](https://overpay.com/zcash-build). Sign in, check available credits and create a limited developer key via **Developer keys**. The promotion may be paused or exhausted. Do not assume the credits exist. Set `OVERPAY_API_KEY` in the root `.env`. Compare the listing ID and model with [the inference listing](https://overpay.com/docs/services/inference). The example uses `mistralai/mistral-large-2512`, which delivered a report during the integration check.
- Only when you intend to spend credits, set `ENABLE_PAID_INFERENCE=true` and restart the app. Each new real order counts toward `OVERPAY_MAX_ORDERS`, including smoke calls. The count persists in this database. Set an independent spend limit in Overpay. The template allows three orders, each capped at five cents. Rejected attempts also consume a slot even when the provider captures zero credits. Avoid switching databases to reset the count.
- Before offering a real purchase, the API checks [core credits](https://overpay.com/docs/reference/credits), the configured order budget, the current PR and the customer's consent. The AI provider may see the sanitized payload. Review the actual input and do not use confidential work. The service uses [metered orders](https://overpay.com/docs/reference/orders) with stable retry identifiers. No automatic top-ups.

## Run and verify

```sh
make migrate
make doctor
make invites
make dev
```

The invitations are sensitive and printed once to the operator's terminal. They last one hour. Redeem them privately in four different browser profiles through **Sign in**. A replacement link for the same user can be issued with `make invites USER_ID=d`, preserving the identity and its previous actions. Member letters are a, b, c and d. The initial roster is configured in `backend/cli.py`.

While signed in, open **Testnet → Check again** for a read-only check of both accounts. In a second terminal run `make doctor` again. It reads readiness and does not place orders. Use `make check-overpay` to check credentials and core balance with GET requests only. In enabled testnet mode it also reads the latest diagnostic for the configured model. Signed-in users can open the network badge to see the saved check without seeing account data. A separate, explicitly paid diagnostic is `make smoke-overpay`. It submits the bundled KZT example with an authorization ceiling of two cents only if testnet and paid inference are enabled. Save quota for the actual service purchase. A diagnostic alone is insufficient for the challenge.

Complete the [walkthrough](demo.md). The testnet UI contains no simulation buttons. The treasurer should recheck the approved version, amount, beneficiary, fees and available notes immediately before externally signing. After the wallet broadcasts, record its transaction ID. The worker checks [outgoing history](https://zecd.org/rpc/wallet-history.html), amount, receiver, block height and confirmations. An unknown or pending record never authorizes a second payment. Resolve all ambiguous payments manually with the signing wallet owner.

Save sanitized evidence of the actual outcomes, update [verification.md](verification.md), turn off paid calls and revoke temporary keys when no longer needed. Returning to `APP_MODE=fixture` restores the separate demo board after a restart.
