import time, logging, httpx
from sqlalchemy import select, or_
from .db import Session, Meta, Job, Submission, Task, Round, Invoice, Payout
from .config import SIM, now, Offline
from . import domain as d
from .integrations import github, overpay, zcash

log = logging.getLogger("worker")


def process_job(only_id=None):
    with Session.begin() as db:
        j = db.scalar(
            select(Job)
            .where(Job.id == only_id if only_id else True)
            .where(Job.status.in_(["queued", "processing"]), Job.lease <= now())
            .order_by(Job.created)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not j:
            return False
        j.lease = now() + 100
        j.attempts += 1
        if not overpay.enabled() or (
            not j.order and j.started and now() - j.started >= 86400
        ):
            j.status = "attention"
            return True
        v = db.get(Submission, j.sub) if j.sub else None
        t = db.get(Task, v.task) if v else None
        if v and v.stale and not j.started:
            j.status = "attention"
            return True
        if not j.started:
            j.started = now()
        j.status = "processing"
    status = "processing"
    result = None
    order = j.order
    changed = False
    try:
        if v and not order and j.attempts == 1:
            if github.snapshot(t.repo, v.pr, t.sim_revision, True) != (v.base, v.head):
                changed = True
                raise ValueError()
        if not order:
            if (
                j.attempts > 1
                and v
                and (
                    v.stale
                    or github.snapshot(t.repo, v.pr, t.sim_revision, True)
                    != (v.base, v.head)
                )
            ):
                raise ValueError()
            order = overpay.place(j)
            with Session.begin() as db:
                d.lock(db, Job, j.id).order = order
            j.order = order
        criteria, files = (t.criteria, v.snapshot["files"]) if v else overpay.example()
        result = overpay.read(j, criteria, files)
        if result:
            status = "delivered"
            if v:
                changed = github.snapshot(t.repo, v.pr, t.sim_revision, True) != (
                    v.base,
                    v.head,
                )
    except overpay.ModelUnavailable:
        status = "attention"
        result = {"failure": "upstream_unavailable"}
    except (Offline, httpx.HTTPError):
        status = "attention" if j.attempts >= 12 else "processing"
    except Exception:
        status = "attention"
    with Session.begin() as db:
        if t:
            task = d.lock(db, Task, t.id)
            if changed and task.sub == v.id:
                d.invalidate(db, task)
        row = d.lock(db, Job, j.id)
        if row.status != "processing" or row.attempts != j.attempts:
            return True
        row.status = status
        row.result = (
            result if status == "delivered" or (result or {}).get("failure") else None
        )
        row.lease = now() + min(60, 2 ** min(j.attempts, 6))
        if t and status in ("delivered", "attention"):
            d.event(
                db,
                task,
                "Review "
                + ("delivered" if status == "delivered" else "needs attention")
                + " · "
                + v.head[:9],
            )
    return True


def poll_invoice():
    with Session.begin() as db:
        i = db.scalar(
            select(Invoice)
            .where(Invoice.lease <= now(), Invoice.checked <= now() - 12)
            .order_by(Invoice.checked)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not i:
            return
        i.lease = now() + 60
    seen, conf = zcash.receipts(i)
    proof = (
        d.preflight(i.task, i.sub)
        if i.sub and i.state == "pending" and conf >= i.amount
        else None
    )
    with Session() as db:
        t = d.active(db, i.task)
        row = d.lock(db, Invoice, i.id)
        if proof and t.sub == i.sub and t.state == "review":
            v = db.get(Submission, t.sub)
            if proof[2] != (v.base, v.head):
                d.invalidate(db, t)
        d.reconcile(db, t, row, seen, conf)
        row.lease = now() + (10 if row.state == "pending" else 180)
        db.commit()


def poll_transfer():
    with Session.begin() as db:
        p = db.scalar(
            select(Payout)
            .where(Payout.state == "pending", Payout.checked <= now() - 10)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not p:
            return
        p.checked = now()
    try:
        status = zcash.verify(p)
    except Offline:
        if now() - p.created < 3600:
            return
        status = "reconcile"
    if status == "pending":
        return
    with Session.begin() as db:
        t = d.lock(db, Task, p.task)
        p = d.lock(db, Payout, p.id)
        if p.state != "pending":
            return
        t.state = p.state = status
        d.event(
            db,
            t,
            "Reward paid · Verified outgoing transfer"
            if status == "paid"
            else "Transfer needs reconciliation",
        )


def maintenance():
    with Session.begin() as db:
        db.merge(Meta(id="worker", value=now()))
        ids = set(
            db.scalars(
                select(Round.task).where(
                    Round.closed.is_(None), Round.deadline <= now()
                )
            )
        )
        ids.update(
            db.scalars(
                select(Task.id).where(
                    or_(
                        (Task.state == "funding") & (Task.fund_by <= now()),
                        Task.state.in_(["open", "changes", "in_progress", "stale"])
                        & (Task.work_by <= now()),
                    )
                )
            )
        )
        for i in db.scalars(
            select(Invoice)
            .where(Invoice.state == "pending", Invoice.expires <= now())
            .with_for_update(skip_locked=True)
        ):
            i.state = "expired"
            if i.confirmed:
                i.flag = "Manual settlement"
    for tid in ids:
        with Session() as db:
            d.active(db, tid)


def main():
    while True:
        for action in [maintenance, process_job, poll_transfer] + (
            [] if SIM else [poll_invoice]
        ):
            try:
                action()
            except Exception as e:
                log.warning("%s delayed (%s)", action.__name__, type(e).__name__)
        time.sleep(1)


if __name__ == "__main__":
    main()
