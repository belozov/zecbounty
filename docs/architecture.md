# Architecture and recovery

```text
Browser ── same-origin /api ── Next.js ── FastAPI ── PostgreSQL
                                            │          │
                              public GitHub PR      worker
                                            │          ├── zecd treasury viewer
                                       frozen diff     ├── zecd service viewer
                                                       └── Overpay orders
Treasurer ── external signing wallet ── Zcash Testnet ── wallet history
```

The [API schema](openapi.json) describes accepted bodies and endpoints. See [frontend types](../frontend/app/types.ts) for response shapes and [server projections](../backend/views.py) for viewer-specific serialization. The running API exposes `/api/openapi.json`. Every write requires the configured origin, a server-issued HttpOnly session cookie after sign-in, and `X-ZB: 1`. Invoice and payout mutations also require an `Idempotency-Key`. Invitation tokens are random and expire after one hour. Session tokens expire after a day. Only keyed digests are stored. Fixture sign-in routes are absent in testnet.

## Decisions

PostgreSQL separates `zb_fixture`, `zb_testnet` and the test schemas. All task mutations lock the parent task before touching rounds. A partial unique index limits the task to one live round. One unique ballot per council member per round is allowed. The second matching vote closes the round with counts. A timed-out round cannot approve work. A treasurer may reopen an expired review if its version remains current. The selected contributor cannot occupy a council seat. Comments are independent public feedback.

The immutable version consists of fixed terms, base repository, PR, base SHA and head SHA. The server re-reads GitHub after collecting patches. It checks again before the order, result, vote and payout preparation. An observed change supersedes prior approvals and an unsigned intent. If the external signer has already sent a transfer, reconcile its original intent before any further action. The application cannot prevent out-of-band changes between the final check and signing.

## Funds and review delivery

Amounts are integer zatoshis. Each invoice has a purpose and a unique local address. Polls replace observed totals. Eligible contribution credits are capped at the task target. A complete service payment reserves an AI job once in a transaction. The treasury cannot be credited from a service invoice. An in-app payout needs the original decision, full task funding, wallet spendability and one unique outgoing transaction. One transfer per payout is supported.

The worker acquires limited-duration database leases, releases locks before external requests and stores the provider order reference. Errors back off between attempts. The saved body, session UUID and retry key prevent normal duplicate orders. A lost create response can be looked up by session ID. After 24 hours without an order ID, stop for human reconciliation. Insufficient funds, malformed output and invalid delivery need operator attention. Inspect the provider receipt before any manual settlement. No secret or raw order should be pasted into support channels.

## Security boundary

Viewing wallets expose payment history to the operator. Public terms and feedback are not secret. Only small public PR text is eligible. Changes are never executed. The buyer can inspect the filtered payload. Files and partial coverage are listed. Model output is schema checked, rendered as text and detached from vote and payout actions. The operator must restrict local access to the environment, database, RPC and stored review inputs. Technical references include [GitHub PRs](https://docs.github.com/en/rest/pulls/pulls), [Overpay privacy](https://overpay.com/docs/protocol/privacy), [order retries](https://overpay.com/docs/reference/orders) and the [event technical guide](https://buildz.cash/guides/TECHNICAL-GUIDE.md).
