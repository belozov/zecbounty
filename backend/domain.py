from sqlalchemy import select, func, text
from .db import (
    Task,
    Submission,
    Invoice,
    Job,
    Event,
    Round,
    Vote,
    Payout,
    RequestKey,
    Session,
)
from .config import now, require, uid, digest, SIM, env
from .integrations import github, overpay


def event(db, t, msg, feedback=None):
    db.add(Event(task=t.id, message=msg, feedback=feedback))


def lock(db, table, key):
    val = db.get(table, key, with_for_update=True, populate_existing=True)
    require(val, "Record not found.", 404)
    return val


def total(db, t):
    return db.scalar(
        select(func.coalesce(func.sum(Invoice.credited), 0)).where(
            Invoice.task == t.id, Invoice.purpose == "funding"
        )
    )


def current(db, t):
    return db.scalar(select(Round).where(Round.task == t.id, Round.closed.is_(None)))


def close(db, t, r, result):
    yes = "accept" if r.sub else "fund"
    votes = list(db.scalars(select(Vote.choice).where(Vote.round == r.id)))
    r.result = {
        "yes": votes.count(yes),
        "no": len(votes) - votes.count(yes),
        "missing": 3 - len(votes),
    }
    r.closed = now()
    r.outcome = result
    t.state = result
    event(
        db,
        t,
        ("Work review" if r.sub else "Proposal") + " · " + result.replace("_", " "),
    )


def expire(db, t):
    r = current(db, t)
    if r and r.deadline <= now():
        close(db, t, r, "review_expired" if r.sub else "expired")
    if (t.state == "funding" and t.fund_by <= now()) or (
        t.state in ("open", "in_progress", "changes", "stale") and t.work_by <= now()
    ):
        t.state = "settlement"
        event(db, t, "Deadline passed · Manual settlement")
    if db.is_modified(t):
        db.commit()
        return True
    return False


def active(db, task_id):
    t = lock(db, Task, task_id)
    if expire(db, t):
        t = lock(db, Task, task_id)
    return t


def cast(db, t, r, user, choice):
    require(user in r.seats and user != t.developer, "Council members only.", 403)
    opts = ["accept", "changes"] if r.sub else ["fund", "decline"]
    require(choice in opts, "Invalid choice.", 422)
    prior = db.scalar(select(Vote).where(Vote.round == r.id, Vote.user == user))
    if prior:
        require(prior.choice == choice, "Vote already recorded.")
        return
    require(
        not r.closed
        and r.deadline > now()
        and t.state == ("review" if r.sub else "voting")
        and t.sub == r.sub,
        "Voting closed.",
    )
    db.add(Vote(round=r.id, user=user, choice=choice))
    if (
        db.scalar(
            select(func.count())
            .select_from(Vote)
            .where(Vote.round == r.id, Vote.choice == choice)
        )
        >= 2
    ):
        close(
            db,
            t,
            r,
            {
                "fund": "funding",
                "decline": "declined",
                "changes": "changes",
                "accept": "authorized",
            }[choice],
        )


def preflight(task_id, subid=None):
    """Fetch remote metadata with no open row lock. Return the checked version."""
    with Session() as s:
        t = s.get(Task, task_id)
        require(t, "Task not found.", 404)
        sid = subid or t.sub
        if not sid:
            return None
        v = s.get(Submission, sid)
        require(v and v.task == task_id, "Unknown version.", 404)
        args = t.repo, v.pr, t.sim_revision
    return sid, args[2], github.snapshot(*args, metadata=True)


def fresh(db, t, proof):
    require(
        proof and t.sub == proof[0] and t.sim_revision == proof[1],
        "Refresh to check the current version.",
    )
    v = db.get(Submission, t.sub)
    if (v.base, v.head) != proof[2] or v.stale:
        invalidate(db, t)
        db.commit()
        require(False, "Code changed. Submit the new version for a fresh vote.")
    return v


def invalidate(db, t):
    if t.state in ("paid", "pending", "reconcile"):
        return
    v = db.get(Submission, t.sub)
    if v.stale:
        return
    v.stale = now()
    r = current(db, t)
    if r:
        close(db, t, r, "stale")
    t.state = "stale"
    for p in db.scalars(
        select(Payout).where(Payout.task == t.id, Payout.state == "prepared")
    ):
        p.state = "void"
    event(db, t, "Commit changed · Previous decision superseded")


def key_for(db, user, path, key, body):
    require(key and len(key) <= 120, "An Idempotency-Key is required.", 422)
    k = digest(user + "|" + path + "|" + key)
    h = digest(body)
    prev = db.get(RequestKey, k)
    if prev:
        require(prev.fingerprint == h, "Request key was reused with different input.")
        return prev
    row = RequestKey(id=k, fingerprint=h, resource="")
    db.add(row)
    return row


def remaining_orders(db):
    count = db.scalar(select(func.count()).select_from(Job))
    pending = db.scalar(
        select(func.count())
        .select_from(Invoice)
        .where(
            Invoice.purpose == "review",
            Invoice.state == "pending",
            Invoice.expires > now(),
        )
    )
    return max(0, int(env("OVERPAY_MAX_ORDERS", "0")) - count - pending)


def budget(db):
    if SIM:
        return
    db.execute(text("SELECT pg_advisory_xact_lock(9801103)"))
    require(
        overpay.enabled() and remaining_orders(db) > 0,
        "Review orders are disabled or at their limit.",
        503,
    )


def reconcile(db, t, i, seen, confirmed):
    i.checked = now()
    if confirmed < i.confirmed:
        i.flag = "Confirmation lost"
        if i.purpose == "funding" and t.state not in ("paid", "pending", "reconcile"):
            r = current(db, t)
            if r:
                close(db, t, r, "settlement")
            t.state = "settlement"
            event(db, t, "Funding needs reconciliation")
        if i.purpose == "review":
            j = db.scalar(select(Job).where(Job.invoice == i.id))
            if j and not j.started:
                j.status = "attention"
    i.seen = seen
    i.confirmed = confirmed
    old = i.credited
    if i.state != "pending":
        if confirmed > i.credited:
            i.flag = "Surplus or late payment"
        return
    review = i.purpose == "review"
    if (
        i.expires <= now()
        or (review and (i.sub != t.sub or t.state != "review"))
        or (not review and t.state != "funding")
    ):
        i.state = "expired"
        if confirmed:
            i.flag = "Manual settlement"
        return
    if review:
        if confirmed < i.amount:
            return
        v = db.get(Submission, i.sub)
        i.credited = i.amount
        i.state = "paid"
        if not SIM:
            db.execute(text("SELECT pg_advisory_xact_lock(9801103)"))
        if not SIM and (
            not overpay.enabled()
            or db.scalar(select(func.count()).select_from(Job))
            >= int(env("OVERPAY_MAX_ORDERS", "0"))
        ):
            i.flag = "Manual settlement"
            return
        ident = uid()
        db.add(
            Job(
                id=ident,
                invoice=i.id,
                sub=v.id,
                status="queued",
                body=overpay.payload(ident, t.criteria, v.snapshot["files"]),
            )
        )
        event(db, t, "Review purchase confirmed")
    else:
        i.credited = min(confirmed, i.amount, t.target - total(db, t) + old)
        if i.credited == i.amount:
            i.state = "paid"
        if total(db, t) >= t.target:
            t.state = "open"
            event(db, t, "Reward funded · Applications open")
    if confirmed > i.credited:
        i.flag = "Surplus for manual settlement"
