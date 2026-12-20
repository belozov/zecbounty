"use client";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  ArrowLeft,
  Check,
  Clock3,
  Copy,
  GitPullRequest,
  ShieldCheck,
  Sparkles,
  Vote,
  Wallet,
} from "lucide-react";
import { Findings } from "../../review";
import { Modal, useBoard } from "../../shell";
import { Git, Pixel } from "../../art";
import { Money, Status } from "../../board";
import {
  api,
  Task,
  Submission,
  Invoice,
  amount,
  date,
  state,
} from "../../types";

function CopyButton({ value, title }: { value: string; title: string }) {
  const [status, set] = useState(title);
  return (
    <button
      className="btn"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          set("Copied");
        } catch {
          set("Copy manually");
        }
        setTimeout(() => set(title), 2000);
      }}
    >
      <Copy />
      {status}
    </button>
  );
}
function Report({ s, task }: { s: Submission; task: Task }) {
  const { sim } = useBoard();
  const r = s.review;
  return (
    <div className="stack">
      <div className="flex gap-2 items-center">
        <Sparkles />
        <h3>{sim ? "Simulated AI review" : "Overpay AI review"}</h3>
      </div>
      {r.result ? (
        <>
          <p>
            {r.result.findings.filter((x) => x.status === "supported").length}{" "}
            of {r.result.findings.length} criteria supported · {r.result.model}{" "}
            ·{" "}
            {r.result.cost === null ? "Cost unavailable" : "$" + r.result.cost}{" "}
            · Order {r.order}
          </p>
          <Findings
            criteria={task.criteria}
            result={r.result}
            source={sim ? undefined : { repo: task.repo, head: s.head }}
          />
          <small>
            The model did not run the code. Council members decide whether to
            accept it.
          </small>
        </>
      ) : r.failure === "upstream_unavailable" ? (
        <p className="notice">
          Payment received. The model provider could not deliver the review.
          Contact the operator with the order reference {r.order}. Do not pay
          again. You can still review the changes manually.
        </p>
      ) : (
        <p>
          {
            (
              {
                reserved: "One buyer has reserved this review.",
                available:
                  "Compare the submitted changes with each requirement before voting. One purchase shares the report with the council.",
                attention:
                  "Payment received · Review needs attention. Contact the operator without paying again.",
                queued: "Payment received · Waiting for the worker.",
                processing: "Payment received · Generating your report…",
                delivered: "Review delivered to the buyer and council.",
              } as Record<string, string>
            )[r.status]
          }
        </p>
      )}
    </div>
  );
}
export default function Detail() {
  const { id } = useParams<{ id: string }>(),
    path = "/bounties/" + id;
  const { user, members, sim, sign, overpay } = useBoard();
  const [task, set] = useState<Task>(),
    [err, error] = useState(""),
    [busy, wait] = useState(false),
    [modal, open] = useState(""),
    [iid, select] = useState(""),
    [tx, setTx] = useState(""),
    [note, comment] = useState("");
  const seq = useRef(0),
    keys = useRef<Record<string, string>>({});
  const load = useCallback(async () => {
    const n = ++seq.current;
    try {
      const data = await api<Task>(path);
      if (n === seq.current) set(data);
    } catch (e) {
      error((e as Error).message);
    }
  }, [path]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => {
      if (!document.hidden) void load();
    }, 3500);
    return () => clearInterval(timer);
  }, [load]);
  if (!task)
    return (
      <div className="center">
        {err || "Loading bounty…"}
        {err && (
          <button className="btn" onClick={load}>
            Retry
          </button>
        )}
      </div>
    );
  const t = task,
    stage = t.state,
    r = t.round,
    s = t.submissions[0],
    rev = s?.review,
    p = t.payout,
    inv = t.invoices.find((i) => i.id === iid);
  const isDev = t.developer === user?.id,
    isTreasurer = user?.role === "Treasurer",
    council = t.council.includes(user?.id || "");
  const name = (id: string) =>
    members.find((m) => m.id === id)?.name || "Member " + id.toUpperCase();
  const pay = (i: Invoice) => {
    select(i.id);
    open("Payment request");
  };
  async function send<T = unknown>(
    url: string,
    body: object = {},
    after?: (data: T) => void,
  ) {
    if (busy) return;
    wait(true);
    error("");
    const k = url + JSON.stringify(body);
    try {
      keys.current[k] ??= crypto.randomUUID();
      const data = await api<T>(url, body, "POST", keys.current[k]);
      delete keys.current[k];
      await load();
      after?.(data);
    } catch (e) {
      error((e as Error).message);
      await load();
    } finally {
      wait(false);
    }
  }
  const choice = (c: string) =>
    send("/rounds/" + r!.id + "/votes", {
      choice: c,
      version: s?.head || null,
    });
  const prepare = () =>
    send(path + "/payouts", { head: s.head, consent: true }, () =>
      open("Confirm reward"),
    );
  const close = () => {
    error("");
    open("");
  };
  const simTx = () =>
    Array.from(crypto.getRandomValues(new Uint8Array(32)), (n) =>
      n.toString(16).padStart(2, "0"),
    ).join("");
  const current = ["voting", "declined", "expired"].includes(stage)
    ? 0
    : ["funding", "settlement"].includes(stage)
      ? 1
      : ["open", "in_progress"].includes(stage)
        ? 2
        : ["review", "changes", "stale", "review_expired"].includes(stage)
          ? 3
          : 4;
  return (
    <>
      <Link className="back" href="/">
        <ArrowLeft /> Bounty board
      </Link>
      <div className="flex items-center gap-4 mb-5">
        <Pixel n={t.icon} />
        <div className="min-w-0">
          <h1>{t.title}</h1>
          <div className="flex items-center gap-2 mt-2 subtle break-all">
            <Git />
            {sim ? (
              t.repo
            ) : (
              <a
                href={"https://github.com/" + t.repo}
                target="_blank"
                rel="noreferrer"
              >
                {t.repo}
              </a>
            )}
            {t.issue && (
              <a className="underline" href={t.issue}>
                Issue
              </a>
            )}
          </div>
        </div>
      </div>
      <div className="steps mb-5">
        {["Proposal", "Funding", "Developer", "Review", "Reward"].map(
          (x, i) => (
            <span key={x} className={i === current ? "here" : ""}>
              {i < current &&
              !["expired", "declined", "settlement"].includes(stage) ? (
                <Check />
              ) : (
                i + 1
              )}{" "}
              {x}
            </span>
          ),
        )}
      </div>
      {err && !modal && (
        <p className="error mb-4" role="alert">
          {err}
        </p>
      )}
      <div className="detail">
        <div className="stack">
          <section className="panel blockPanel">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2>Overview</h2>
              <Status value={stage} />
            </div>
            <p>{t.description}</p>
            <hr />
            <h3>Acceptance criteria</h3>
            {Object.entries(t.criteria).map(([k, v]) => (
              <div className="flex items-start gap-3" key={k}>
                <span className="tag">{k}</span>
                <span>{v}</span>
              </div>
            ))}
            <details>
              <summary>Locked terms</summary>
              <p className="mt-2">
                Proposed by {name(t.author)} · Council seats{" "}
                {t.council.map(name).join(", ")}. Funding closes{" "}
                {date(t.fund_by)}. Work due {date(t.work_by)}. Review window{" "}
                {t.window} hours. The treasury covers fees separately. Late,
                excess and unsuccessful funding requires manual settlement.
              </p>
            </details>
          </section>
          <section className="panel blockPanel">
            <div className="flex items-center gap-2">
              <GitPullRequest />
              <h2>Work & AI review</h2>
            </div>
            {t.developer ? (
              <div>
                Assigned to <strong>{name(t.developer)}</strong>
              </div>
            ) : (
              <p>
                {stage === "open"
                  ? "Applications are open. The treasurer selects a developer."
                  : "The developer can submit a GitHub pull request once the reward is funded and an applicant is selected."}
              </p>
            )}
            {stage === "open" && user && (
              <>
                {isTreasurer ? (
                  t.applicants.length ? (
                    t.applicants.map((u) => (
                      <button
                        key={u}
                        disabled={busy}
                        className="btn primary"
                        onClick={() => send(path + "/assignment", { user: u })}
                      >
                        Assign {name(u)}
                      </button>
                    ))
                  ) : (
                    <small>No applications yet.</small>
                  )
                ) : council ? (
                  <small>Council members cannot apply for this bounty.</small>
                ) : t.applied ? (
                  <div className="notice">Application submitted</div>
                ) : (
                  <button
                    className="btn primary"
                    disabled={busy}
                    onClick={() => send(path + "/applications")}
                  >
                    Apply for bounty
                  </button>
                )}
              </>
            )}
            {isDev &&
              s &&
              sim &&
              ["review", "changes", "authorized", "review_expired"].includes(
                stage,
              ) && (
                <button
                  className="btn"
                  disabled={busy}
                  onClick={() => send("/sim/revise/" + id)}
                >
                  Simulate updated commit
                </button>
              )}
            {isDev && ["in_progress", "stale", "changes"].includes(stage) && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  send(
                    path + "/submissions",
                    Object.fromEntries(new FormData(e.currentTarget)),
                  );
                }}
              >
                <label>
                  Pull request URL
                  <input
                    required
                    name="pr"
                    type="url"
                    defaultValue={
                      s?.pr ||
                      (sim ? "https://github.com/" + t.repo + "/pull/1" : "")
                    }
                  />
                </label>
                <label>
                  Orchard testnet payout address
                  <input
                    name="recipient"
                    required
                    defaultValue={sim ? "sim-orchard-developer" : ""}
                  />
                </label>
                <small>Use the same payout address for revisions.</small>
                <button className="btn primary" disabled={busy}>
                  Submit work
                </button>
              </form>
            )}
            {s && (
              <>
                <div className="soft">
                  {s.stale && (
                    <div className="notice">
                      Outdated version · Submit a new commit for a fresh vote.
                    </div>
                  )}
                  {sim ? (
                    <code>{s.pr}</code>
                  ) : (
                    <a
                      className="underline"
                      target="_blank"
                      href={s.pr}
                      rel="noreferrer"
                    >
                      {s.pr}
                    </a>
                  )}
                  <code>
                    Commit ·{" "}
                    {sim ? (
                      s.head
                    ) : (
                      <a
                        className="underline"
                        rel="noreferrer"
                        target="_blank"
                        href={
                          "https://github.com/" + t.repo + "/commit/" + s.head
                        }
                      >
                        {s.head}
                      </a>
                    )}
                  </code>
                  <small>Base · {s.base}</small>
                </div>
                {s.preview && s.preview.excluded.length > 0 && (
                  <p className="notice">
                    Partial evidence. Check excluded and truncated files
                    manually.
                  </p>
                )}
                <Report s={s} task={t} />
                {s.preview && (
                  <details>
                    <summary>
                      Review input · {Object.keys(s.preview.files).length} files
                    </summary>
                    <pre>{JSON.stringify(s.preview, null, 2)}</pre>
                  </details>
                )}
                {stage === "review" &&
                  !s.stale &&
                  user &&
                  rev.status === "available" &&
                  (rev.enabled &&
                  t.wallet_ready &&
                  s.preview &&
                  Object.keys(s.preview.files).length ? (
                    <button
                      className="btn primary"
                      disabled={busy}
                      onClick={() => open("Sponsor a review")}
                    >
                      <Sparkles />
                      Verify with AI · {amount(rev.price)} TAZ
                    </button>
                  ) : (
                    <p className="notice">
                      AI purchase unavailable. Check the wallet, service credits
                      and included files. Manual review is available.
                    </p>
                  ))}
                {rev.invoice && rev.status === "reserved" && (
                  <button
                    className="btn"
                    onClick={() => {
                      select(rev.invoice!);
                      open("Payment request");
                    }}
                  >
                    View review invoice
                  </button>
                )}
                {t.submissions.slice(1).map((old) => (
                  <details key={old.id}>
                    <summary>Outdated report · {old.head.slice(0, 10)}</summary>
                    <div className="mt-4">
                      <Report s={old} task={t} />
                    </div>
                  </details>
                ))}
                {(isDev || council) && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      send(
                        "/submissions/" + s.id + "/feedback",
                        { message: note },
                        () => comment(""),
                      );
                    }}
                  >
                    <label>
                      Public feedback
                      <textarea
                        maxLength={600}
                        required
                        value={note}
                        onChange={(e) => comment(e.target.value)}
                        placeholder="Describe what you checked. Do not include private details."
                      />
                    </label>
                    <button disabled={busy} className="btn">
                      Post feedback
                    </button>
                  </form>
                )}
              </>
            )}
          </section>
          <section className="panel blockPanel">
            <h2>Activity</h2>
            {t.events.map((e, i) => (
              <div key={i} className="activity">
                <i />
                <div>
                  {e.message}
                  <small>
                    {date(e.at)}
                    {e.feedback
                      ? " · " +
                        t.submissions
                          .find((k) => k.id === e.feedback)
                          ?.head.slice(0, 8)
                      : ""}
                  </small>
                </div>
              </div>
            ))}
          </section>
        </div>
        <aside className="stack">
          {!user && (
            <button className="btn primary" onClick={sign}>
              Sign in to participate
            </button>
          )}
          <section className="panel blockPanel">
            <div className="flex gap-2 items-center">
              <Wallet />
              <h2>Funding</h2>
            </div>
            <Money t={t} />
            <p>
              {amount(t.pending)} TAZ pending · {amount(t.target - t.funded)}{" "}
              TAZ remaining
            </p>
            {t.deadline && (
              <small className="flex items-center gap-2">
                <Clock3 />
                {date(t.deadline)}
              </small>
            )}
            {stage === "funding" &&
              user &&
              (t.wallet_ready ? (
                <button
                  className="btn primary"
                  onClick={() => open("Contribute to reward")}
                >
                  Contribute
                </button>
              ) : (
                <div className="notice">
                  Testnet wallets require configuration.
                </div>
              ))}
            {t.invoices.map((i) => (
              <button
                className="soft text-left"
                key={i.id}
                onClick={() => pay(i)}
              >
                <strong>
                  {i.purpose === "review" ? "AI review" : "Contribution"} ·{" "}
                  {amount(i.amount)} TAZ
                </strong>
                <small>
                  {i.state} · {i.flag || "View invoice"}
                </small>
              </button>
            ))}
          </section>
          <section className="panel blockPanel">
            <div className="flex items-center gap-2">
              <Vote />
              <h2>Council decisions</h2>
            </div>
            <p>
              Two of three members decide each round. Individual votes stay
              hidden from the public.
            </p>
            {r && (
              <>
                <h3>{r.sub ? "Accept this commit?" : "Fund this proposal?"}</h3>
                <div>
                  {r.turnout} / 3 votes cast ·{" "}
                  {r.eligible ? "Eligible" : "Observer"}
                </div>
                {r.sub && <code>{s.head}</code>}
                {r.can_vote ? (
                  <>
                    <small>Votes are final.</small>
                    <div className="flex gap-2 flex-wrap">
                      <button
                        disabled={busy}
                        className="btn primary"
                        onClick={() => choice(r.sub ? "accept" : "fund")}
                      >
                        {r.sub ? "Accept work" : "Fund proposal"}
                      </button>
                      <button
                        className="btn"
                        disabled={busy}
                        onClick={() => choice(r.sub ? "changes" : "decline")}
                      >
                        {r.sub ? "Request changes" : "Decline"}
                      </button>
                    </div>
                  </>
                ) : (
                  <p className="notice">
                    {r.voted
                      ? "Vote recorded. Waiting for a majority."
                      : r.eligible
                        ? "Voting closed."
                        : "Only the fixed council can vote."}
                  </p>
                )}
              </>
            )}
            {t.rounds
              .filter((v) => v.closed)
              .map((v) => (
                <div key={v.id} className="soft">
                  <strong>
                    {v.sub ? "Work" : "Proposal"} · {state[v.outcome]}
                  </strong>
                  {v.sub && (
                    <code>
                      {t.submissions
                        .find((k) => k.id === v.sub)
                        ?.head.slice(0, 10)}
                    </code>
                  )}
                  <small>
                    {v.result.yes} for · {v.result.no} against ·{" "}
                    {v.result.missing} missing
                  </small>
                  <small>{date(v.closed)}</small>
                </div>
              ))}
            {isTreasurer && stage === "review_expired" && (
              <button
                className="btn"
                onClick={() => send(path + "/review-rounds")}
              >
                Reopen review
              </button>
            )}
          </section>
          <section className="panel blockPanel">
            <div className="flex items-center gap-2">
              <ShieldCheck />
              <h2>Reward</h2>
            </div>
            <p>
              {stage === "paid"
                ? "Paid · " +
                  amount(t.target) +
                  " TAZ verified" +
                  (sim ? " in simulation" : " on testnet")
                : stage === "pending"
                  ? "Checking the outgoing transfer. Do not pay again."
                  : stage === "authorized"
                    ? "The council approved this commit. The treasurer signs in a separate wallet."
                    : ["reconcile", "settlement"].includes(stage)
                      ? "Needs reconciliation. Contact the treasurer. Do not resend."
                      : "The treasurer can prepare the reward once the council accepts a specific version."}
            </p>
            {isTreasurer && stage === "authorized" && (
              <button className="btn primary" disabled={busy} onClick={prepare}>
                Prepare payout
              </button>
            )}
          </section>
        </aside>
      </div>
      {modal && (
        <Modal title={modal} close={close}>
          {modal === "Contribute to reward" && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                send<Invoice>(
                  path + "/contributions",
                  Object.fromEntries(new FormData(e.currentTarget)),
                  pay,
                );
              }}
            >
              <label>
                Amount (TAZ)
                <input
                  required
                  inputMode="decimal"
                  name="amount"
                  defaultValue={amount(t.target - t.funded)}
                />
              </label>
              <p>
                Shielded contribution to the treasury. Excess or late payments
                require manual settlement.
              </p>
              <button disabled={busy} className="btn primary">
                Create invoice
              </button>
            </form>
          )}
          {modal === "Sponsor a review" && s.preview && (
            <>
              {!sim && overpay?.inference === "unavailable" && (
                <p className="notice">
                  The last test of {overpay.model} failed because its provider
                  was unavailable. You can continue with manual review at no
                  cost.
                </p>
              )}
              <p>
                Share this sanitized preview with{" "}
                {sim ? "the simulated model" : "Overpay and its model provider"}
                . One purchase opens a report for you and the council. It does
                not reduce the reward.
              </p>
              <code>{s.head}</code>
              {s.preview.excluded.length > 0 && (
                <p className="notice">
                  Incomplete scope · {s.preview.excluded.join(", ")}
                </p>
              )}
              <pre>{JSON.stringify(s.preview, null, 2)}</pre>
              <button
                className="btn primary"
                disabled={busy}
                onClick={() =>
                  send<Invoice>(
                    "/submissions/" + s.id + "/review-invoice",
                    { consent: true, head: s.head },
                    pay,
                  )
                }
              >
                Confirm preview · {amount(rev.price)} TAZ
              </button>
            </>
          )}
          {modal === "Payment request" && inv && (
            <>
              <small>
                {sim ? "Simulation · No network payments" : "Zcash Testnet"} ·{" "}
                {inv.purpose === "review"
                  ? "AI service wallet"
                  : "Community treasury"}
              </small>
              <h2>
                {amount(inv.amount)} TAZ · {inv.state}
              </h2>
              <p>
                Detected {amount(inv.seen)} · Confirmed {amount(inv.confirmed)}{" "}
                TAZ
              </p>
              {inv.flag && <div className="notice">{inv.flag}</div>}
              {inv.state === "pending" && inv.seen < inv.amount && (
                <>
                  <div className="self-center">
                    <QRCodeSVG value={inv.uri} size={185} marginSize={2} />
                  </div>
                  <code>{inv.address}</code>
                  <div className="flex gap-2 flex-wrap">
                    <CopyButton title="Copy address" value={inv.address} />
                    <CopyButton
                      title="Copy amount"
                      value={amount(inv.amount - inv.seen)}
                    />
                  </div>
                  <small>
                    Remaining {amount(inv.amount - inv.seen)} TAZ · Expires{" "}
                    {date(inv.expires)}
                  </small>
                  {sim ? (
                    <button
                      className="btn primary"
                      disabled={busy}
                      onClick={() => send("/sim/invoices/" + inv.id, {}, close)}
                    >
                      Simulate confirmed payment
                    </button>
                  ) : (
                    <a className="btn primary" href={inv.uri}>
                      Open wallet
                    </a>
                  )}
                </>
              )}
              {inv.state === "pending" && inv.seen >= inv.amount && (
                <p>Waiting for confirmations. Do not pay again.</p>
              )}
            </>
          )}
          {modal === "Confirm reward" && p && s && (
            <>
              <h3>{amount(t.target)} TAZ</h3>
              <code>
                Commit ·{" "}
                {sim ? (
                  s.head
                ) : (
                  <a
                    className="underline"
                    rel="noreferrer"
                    target="_blank"
                    href={"https://github.com/" + t.repo + "/commit/" + s.head}
                  >
                    {s.head}
                  </a>
                )}
              </code>
              <code>Recipient · {p.recipient}</code>
              <p>
                Prepared after two approvals. Verify the PR again immediately
                before signing. The external wallet can act outside this app.
              </p>
              {!sim && (
                <>
                  <button className="btn" disabled={busy} onClick={prepare}>
                    Recheck authorization
                  </button>
                  <label>
                    Signed transaction ID
                    <input value={tx} onChange={(e) => setTx(e.target.value)} />
                  </label>
                </>
              )}
              <button
                disabled={busy || stage !== "authorized"}
                className="btn primary"
                onClick={() =>
                  send(
                    "/payouts/" + p.id + "/record",
                    { txid: sim ? simTx() : tx },
                    close,
                  )
                }
              >
                {sim ? "Simulate signed transfer" : "Record signed transfer"}
              </button>
            </>
          )}
          {err && (
            <div role="alert" className="error">
              {err}
            </div>
          )}
        </Modal>
      )}
    </>
  );
}
