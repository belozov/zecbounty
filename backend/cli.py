import sys, secrets, time, json
import httpx
from .config import Offline
from sqlalchemy import select, text
from .db import (
    Member,
    Task,
    Session,
    Round,
    Login,
    Invoice,
    Submission,
    Meta,
    Job,
    Application,
    Payout,
)
from .config import now, SIM, MODE, digest, uid
from .integrations import github, zcash, overpay
from . import domain as d
from .worker import process_job

people = [
    ("a", "Amina K.", "Council member"),
    ("b", "Daniyar T.", "Council member"),
    ("c", "Mira S.", "Treasurer"),
    ("d", "Arman B.", "Developer"),
]


def members(db):
    for ident, name, role in people:
        if not db.get(Member, ident):
            db.add(Member(id=ident, name=name, role=role))
    db.flush()


def invite(db, ident):
    token = secrets.token_urlsafe(32)
    db.add(Login(id=digest(token), user=ident, kind="invite", expires=now() + 3600))
    return token


def seed():
    if not SIM:
        raise SystemExit("Fixtures disabled.")
    items = [
        (
            "Add KZT support to Zcash transfers",
            "zec-labs/wallet",
            "voting",
            3000000,
            0,
            18,
        ),
        (
            "Build a shielded payment widget",
            "shielded-dev/checkout",
            "funding",
            15000000,
            9750000,
            72,
        ),
        (
            "Create a Zcash block explorer API",
            "zec-tools/explorer",
            "open",
            20000000,
            20000000,
            144,
        ),
        (
            "Translate wallet onboarding to Kazakh",
            "zingo-labs/zingo-pc",
            "review",
            5000000,
            5000000,
            32,
        ),
        (
            "Add QR scanning to the mobile wallet",
            "zec-labs/mobile",
            "funding",
            8000000,
            2400000,
            120,
        ),
        (
            "Design a community grants dashboard",
            "zcash-kz/grants",
            "voting",
            12000000,
            0,
            56,
        ),
        (
            "Improve transaction history filters",
            "zec-labs/wallet",
            "in_progress",
            9000000,
            9000000,
            192,
        ),
        (
            "Publish the testnet setup guide",
            "zec-tools/docs",
            "paid",
            4000000,
            4000000,
            0,
        ),
    ]
    with Session.begin() as db:
        members(db)
        for idx, (title, repo, state, target, amount, h) in enumerate(items):
            if db.get(Task, "demo-" + str(idx)):
                continue
            deadline = now() + 3600 * h
            t = Task(
                id="demo-" + str(idx),
                icon=idx,
                title=title,
                repo=repo,
                description=(
                    "Help people in Kazakhstan check the tenge value of a transfer before they send Zcash. Use a fixed demonstration rate of 40,000 KZT per ZEC."
                    if not idx
                    else title
                    + ". Submit the implementation with a short reproducible example in the linked repository."
                ),
                criteria=(
                    {
                        "C1": "Convert 0.25 ZEC to 10,000 KZT at a rate of 40,000.",
                        "C2": "Show the source and the last update time together.",
                        "C3": "On a rate error preserve the entered amount and show “Rate unavailable”.",
                    }
                    if not idx
                    else {
                        "C1": title,
                        "C2": "Include a reproducible example.",
                        "C3": "Explain the limitations in the documentation.",
                    }
                ),
                target=target,
                author="b" if idx % 2 else "a",
                council=["a", "b", "c"],
                created=now() - idx * 7200 - 3600,
                state="voting",
                fund_by=deadline if state == "funding" else deadline + 86400,
                work_by=deadline + 604800
                if state in ("voting", "funding")
                else deadline + 86400
                if state == "review"
                else deadline,
                window=48,
            )
            db.add(t)
            db.flush()
            d.event(db, t, "Proposal published · Voting open")
            r = Round(task=t.id, deadline=deadline if h else now() + 1, seats=t.council)
            db.add(r)
            db.flush()
            d.cast(db, t, r, "b", "fund")
            if state == "voting":
                continue
            d.cast(db, t, r, "c", "fund")
            i = Invoice(
                task=t.id,
                user="b",
                purpose="funding",
                address=zcash.address("funding"),
                amount=amount,
                expires=now() + 10000,
                state="pending",
            )
            db.add(i)
            db.flush()
            d.reconcile(db, t, i, amount, amount)
            if state in ("funding", "open"):
                continue
            db.add(Application(task=t.id, user="d"))
            t.developer = "d"
            t.state = "in_progress"
            d.event(db, t, "Developer assigned")
            if state == "in_progress":
                continue
            pr = "https://github.com/" + repo + "/pull/12"
            base, head, snap = github.snapshot(repo, pr)
            snap["files"] = {"example.md": title + "\nUsage instructions.\n"}
            v = Submission(
                id=uid(),
                task=t.id,
                pr=pr,
                base=base,
                head=head,
                recipient="sim-orchard-developer",
                snapshot=snap,
            )
            db.add(v)
            db.flush()
            t.sub = v.id
            t.state = "review"
            d.event(db, t, "Commit submitted · Review open")
            r = Round(
                task=t.id,
                deadline=deadline if h else now() + 1000,
                seats=t.council,
                sub=v.id,
            )
            db.add(r)
            db.flush()
            if state == "paid":
                d.cast(db, t, r, "a", "accept")
                d.cast(db, t, r, "b", "accept")
                db.add(
                    Payout(
                        task=t.id,
                        sub=v.id,
                        decision=r.id,
                        recipient=v.recipient,
                        amount=t.target,
                        height=1,
                        state="paid",
                        txid="0" * 64,
                    )
                )
                t.state = "paid"
                d.event(db, t, "Simulated reward paid")
    print("Simulation board ready.")


def doctor():
    print("Mode", MODE)
    with Session() as db:
        print(
            "Database migration",
            db.scalar(text("select version_num from alembic_version")),
        )
        m = db.get(Meta, "worker")
        print(
            "Worker", "ready" if m and m.value > now() - 60 else "no recent heartbeat"
        )
    if SIM:
        print("Simulated GitHub, wallets and AI. No external calls.")
        return
    for label, op in [
        ("Testnet, sync and account separation", zcash.ready),
        ("Public GitHub", lambda: github.get("/rate_limit")),
    ]:
        try:
            op()
            print(label, "ready")
        except Offline as e:
            print(label, "blocked", str(e))
        except Exception as e:
            print(label, "blocked", type(e).__name__)
    print(
        "Overpay configuration",
        "enabled" if overpay.enabled() else "disabled or missing",
    )


def diagnostic_status(j):
    """Repeat only the GET for an existing diagnostic order, even after a restart."""
    try:
        result = overpay.read(j, *overpay.example())
    except overpay.ModelUnavailable:
        return "unavailable"
    except (ValueError, TypeError, KeyError):
        return "attention"
    return "delivered" if result else "attention"


def check_overpay():
    try:
        cents = overpay.credit_cents()
    except Offline as e:
        overpay.record_check(False)
        raise SystemExit(str(e)) from None
    print("Overpay authenticated · core credits USD", format(cents / 100, "f"))
    print(
        "Site mode",
        MODE,
        "· live orders",
        "enabled" if not SIM and overpay.enabled() else "disabled",
    )
    if not SIM and overpay.enabled():
        with Session() as db:
            print("Remaining order slots", d.remaining_orders(db))
            probes = db.scalars(
                select(Job)
                .where(Job.sub.is_(None), Job.invoice.is_(None), Job.order.is_not(None))
                .order_by(Job.created.desc())
            )
            for j in probes:
                if json.loads(j.body["buyer_note"])["model"] == overpay.env(
                    "OVERPAY_MODEL", overpay.DEFAULT_MODEL
                ):
                    try:
                        state = diagnostic_status(j)
                    except (httpx.HTTPError, Offline):
                        overpay.record_check(True)
                        raise SystemExit(
                            "Authenticated. Could not read the previous order."
                        ) from None
                    overpay.record_check(True, state, j.created)
                    print(
                        "Last diagnostic",
                        overpay.env("OVERPAY_MODEL", overpay.DEFAULT_MODEL),
                        state,
                    )
                    return
    overpay.record_check(True)


def smoke():
    if SIM or not overpay.enabled() or "--confirm" not in sys.argv:
        raise SystemExit("Requires enabled testnet and --confirm.")
    if not overpay.available():
        raise SystemExit("Insufficient credits for the authorization.")
    key = uid()
    body = overpay.payload(key, *overpay.example())
    body["authorization_cents"] = min(2, body["authorization_cents"])
    with Session.begin() as db:
        d.budget(db)
        db.add(
            Job(
                id=key,
                status="queued",
                body=body,
            )
        )
    for _ in range(90):
        process_job(key)
        with Session() as db:
            j = db.get(Job, key)
            if j.status == "delivered" and j.result:
                overpay.record_check(True, "delivered", j.created)
                print(j.status, j.result["model"], j.result["cost"])
                return
            if j.status == "attention":
                if (j.result or {}).get("failure") == "upstream_unavailable":
                    overpay.record_check(True, "unavailable", j.created)
                    raise SystemExit(
                        "Model unavailable at Overpay. No automatic retry."
                    )
                overpay.record_check(True, "attention", j.created)
                raise SystemExit("Order needs attention")
        time.sleep(1)
    raise SystemExit("Pending. Check your existing order.")


if __name__ == "__main__":
    op = sys.argv[1]
    if op == "invites":
        with Session.begin() as db:
            members(db)
            for mid, name, _ in people:
                if len(sys.argv) < 3 or sys.argv[2] == mid:
                    print(name, invite(db, mid))
    else:
        {
            "seed": seed,
            "doctor": doctor,
            "smoke": smoke,
            "check-overpay": check_overpay,
        }[op]()
