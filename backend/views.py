from sqlalchemy import select
from .db import (
    Member,
    Application,
    Event,
    Submission,
    Round,
    Vote,
    Payout,
    Job,
    Invoice,
)
from .config import now, coin, SIM, PRICE, env
from .domain import remaining_orders, total
from .integrations import overpay, github


def member(m):
    return dict(id=m.id, name=m.name, role=m.role) if m else None


def invoice(i):
    remaining = max(0, i.amount - i.seen)
    return dict(
        id=i.id,
        amount=i.amount,
        purpose=i.purpose,
        address=i.address,
        expires=i.expires,
        seen=i.seen,
        confirmed=i.confirmed,
        state=i.state,
        flag=i.flag,
        uri=("simulation:" if SIM else "zcash:")
        + i.address
        + "?amount="
        + coin(remaining),
    )


def ballot(db, r, u):
    voters = list(db.scalars(select(Vote.user).where(Vote.round == r.id)))
    return dict(
        id=r.id,
        sub=r.sub,
        deadline=r.deadline,
        outcome=r.outcome,
        result=r.result,
        turnout=len(voters),
        voted=u in voters,
        closed=r.closed,
        eligible=u in r.seats,
        can_vote=not r.closed
        and r.deadline > now()
        and u in r.seats
        and u not in voters,
    )


def review(db, v, u, t):
    j = db.scalar(select(Job).filter_by(sub=v.id))
    i = db.scalar(
        select(Invoice).where(
            Invoice.sub == v.id, Invoice.state.in_(["pending", "paid"])
        )
    )
    ok = u in t.council or (i and i.user == u)
    return dict(
        status=(
            j.status
            if j
            else ("attention" if i and i.flag else "reserved" if i else "available")
        ),
        result=j.result if j and ok and j.status == "delivered" else None,
        failure=(j.result or {}).get("failure")
        if j and ok and j.status == "attention"
        else None,
        order=j.order[:10] if j and ok and j.order else None,
        price=PRICE,
        enabled=overpay.enabled() and (SIM or bool(i or j) or remaining_orders(db) > 0),
        invoice=i.id if i and u == i.user else None,
    )


def submission(db, v, u, t):
    return dict(
        id=v.id,
        pr=v.pr,
        base=v.base,
        head=v.head,
        stale=v.stale,
        preview={
            **v.snapshot,
            "criteria": {k: github.clean(x) for k, x in t.criteria.items()},
        }
        if u
        else None,
        review=review(db, v, u, t),
    )


def events(db, t):
    return [
        dict(message=e.message, at=e.at, feedback=e.feedback)
        for e in db.scalars(
            select(Event).filter_by(task=t.id).order_by(Event.at.desc(), Event.id)
        )
    ]


def view(db, t, u, full=True):
    rs = [
        ballot(db, r, u)
        for r in db.scalars(
            select(Round)
            .filter_by(task=t.id)
            .order_by(Round.created.desc(), Round.closed.desc().nulls_first())
        )
    ]
    active = next((r for r in rs if not r["closed"]), None)
    deadline = (
        active["deadline"]
        if active
        else t.fund_by
        if t.state == "funding"
        else t.work_by
        if t.state in ("open", "changes", "in_progress", "stale")
        else None
    )
    apps = list(db.scalars(select(Application.user).filter_by(task=t.id)))
    data = dict(
        id=t.id,
        title=t.title,
        repo=t.repo,
        author=t.author,
        state=t.state,
        target=t.target,
        funded=total(db, t),
        created=t.created,
        deadline=deadline,
        icon=t.icon,
        round=active,
        applied=u in apps,
        developer=t.developer,
        mine=bool(
            u
            and (
                u in [t.author, t.developer]
                or u in apps
                or db.scalar(select(Invoice.id).filter_by(task=t.id, user=u).limit(1))
            )
        ),
    )
    if not full:
        return data
    inv = list(db.scalars(select(Invoice).filter_by(task=t.id)))
    p = db.scalar(select(Payout).where(Payout.task == t.id, Payout.state != "void"))
    m = db.get(Member, u) if u else None
    treasurer = bool(m and m.role == "Treasurer")
    subs = [
        submission(db, v, u, t)
        for v in db.scalars(
            select(Submission).filter_by(task=t.id).order_by(Submission.created.desc())
        )
    ]
    subs.sort(key=lambda v: v["id"] != t.sub)
    pi = dict(id=p.id, state=p.state) if p else None
    if p and treasurer:
        pi.update(recipient=p.recipient, txid=p.txid)
    return dict(
        **data,
        description=t.description,
        issue=t.issue,
        criteria=t.criteria,
        council=t.council,
        fund_by=t.fund_by,
        work_by=t.work_by,
        window=t.window,
        events=events(db, t),
        rounds=rs,
        submissions=subs,
        payout=pi,
        applicants=apps if treasurer else [],
        pending=sum(
            max(i.seen - i.confirmed, 0) for i in inv if i.purpose == "funding"
        ),
        invoices=[invoice(i) for i in inv if u == i.user],
        wallet_ready=bool(
            SIM
            or (
                env("TREASURY_RPC_URL")
                and env("SERVICE_RPC_URL")
                and env("TREASURY_RPC_FILE")
                and env("SERVICE_RPC_FILE")
            )
        ),
    )
