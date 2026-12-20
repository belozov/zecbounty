import secrets, re
from typing import Annotated
from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel, Field, ConfigDict
from .db import (
    Session,
    Member,
    Login,
    Task,
    Application,
    Submission,
    Round,
    Invoice,
    Payout,
    Meta,
)
from .config import zat, require, now, uid, digest, MODE, SIM, ORIGIN, PRICE, Offline
from . import domain as d, views
from .integrations import github, zcash

app = FastAPI(
    title="ZecBounty",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url=None,
)


@app.middleware("http")
async def gate(request: Request, call_next):
    if request.method not in ("GET", "HEAD") and (
        request.headers.get("origin") != ORIGIN or request.headers.get("x-zb") != "1"
    ):
        return JSONResponse({"detail": "Invalid request origin."}, 403)
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(Offline)
def unavailable(request, e):
    return JSONResponse({"detail": str(e)}, 503)


@app.exception_handler(RequestValidationError)
def invalid(request, e):
    return JSONResponse(
        {
            "detail": "Check "
            + str(e.errors()[0]["loc"][-1])
            + ". "
            + e.errors()[0]["msg"]
        },
        422,
    )


@app.exception_handler(IntegrityError)
def conflict(request, e):
    return JSONResponse(
        {"detail": "Already recorded. Refresh to see the latest state."}, 409
    )


def session():
    with Session() as s:
        yield s


DB = Annotated[Session, Depends(session)]


def identity(request: Request):
    with Session() as s:
        l = s.get(Login, digest(request.cookies.get("zb", "")))
        return l.user if l and l.expires > now() and l.kind == "session" else None


Visitor = Annotated[str | None, Depends(identity)]


def signed(u: Visitor):
    require(u, "Sign in to continue.", 401)
    return u


User = Annotated[str, Depends(signed)]


def treasurer(db, u):
    require(db.get(Member, u).role == "Treasurer", "Treasurer access required.", 403)


def find(db, model, k):
    row = db.get(model, k)
    require(row, "Record not found.", 404)
    return row


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Token(Input):
    token: str = Field(max_length=200)


class Proposal(Input):
    title: str = Field(min_length=4, max_length=110)
    description: str = Field(min_length=5, max_length=2000)
    repo: str
    issue: str = ""
    criteria: list[Annotated[str, Field(min_length=3, max_length=350)]] = Field(
        min_length=1, max_length=8
    )
    target: str
    vote_by: int
    fund_by: int
    work_by: int
    window: int = Field(ge=1, le=720)
    council: list[str] = Field(min_length=3, max_length=3)
    agreed: bool


class Choice(Input):
    choice: str
    version: str | None


class Amount(Input):
    amount: str


class Accept(Input):
    head: str
    consent: bool


class Work(Input):
    pr: str
    recipient: str


class Assign(Input):
    user: str


class Note(Input):
    message: str = Field(min_length=1, max_length=600)


class Tx(Input):
    txid: str = Field(pattern=r"^[a-f0-9]{64}$")


@app.get("/api/health")
def health(db: DB):
    h = db.get(Meta, "worker")
    return dict(mode=MODE, worker=bool(h and h.value > now() - 60))


@app.get("/api/wallets/status")
def wallet_status(u: User):
    """Check both watch wallets on demand, without exposing addresses or balances."""
    if SIM:
        return dict(mode=MODE, ready=False, height=None)
    return dict(mode=MODE, ready=True, height=zcash.ready())


@app.get("/api/me")
def me(db: DB, u: Visitor):
    return dict(
        mode=MODE,
        overpay=d.overpay.last_check() if u else None,
        user=views.member(db.get(Member, u)) if u else None,
        members=[
            views.member(x) for x in db.scalars(select(Member).order_by(Member.id))
        ]
        if u or SIM
        else [],
    )


def login(db, user, res, req):
    logout(db, req, res)
    token = secrets.token_urlsafe(32)
    db.add(Login(id=digest(token), user=user, expires=now() + 86400, kind="session"))
    db.commit()
    res.set_cookie(
        "zb",
        token,
        max_age=86400,
        httponly=True,
        secure=ORIGIN.startswith("https:"),
        samesite="strict",
    )
    return {"ok": True}


@app.delete("/api/sessions/current")
def logout(db: DB, req: Request, res: Response):
    l = db.get(Login, digest(req.cookies.get("zb", "")))
    if l and l.kind == "session":
        db.delete(l)
    db.commit()
    res.delete_cookie("zb")
    return {"ok": True}


@app.post("/api/sessions/redeem")
def redeem(db: DB, body: Token, res: Response, req: Request):
    l = db.get(Login, digest(body.token), with_for_update=True)
    require(
        l and l.kind == "invite" and l.expires > now(),
        "Invalid or expired invitation.",
        403,
    )
    db.delete(l)
    return login(db, l.user, res, req)


@app.get("/api/bounties")
def board(db: DB, u: Visitor):
    return [
        views.view(db, t, u, False)
        for t in db.scalars(select(Task).order_by(Task.created.desc(), Task.id))
    ]


@app.get("/api/bounties/{tid}")
def detail(db: DB, u: Visitor, tid: str):
    t = find(db, Task, tid)
    return views.view(db, t, u)


@app.get("/api/bounties/{tid}/activity")
def history(db: DB, tid: str):
    return views.events(db, find(db, Task, tid))


@app.post("/api/bounties")
def publish(db: DB, u: User, body: Proposal):
    repo = body.repo.removeprefix("https://github.com/").rstrip("/")
    github.validate_repo(repo)
    if not SIM:
        require(
            github.get("/repos/" + repo).get("private") is False,
            "Use a public GitHub repository.",
            422,
        )
    require(
        not body.issue
        or re.fullmatch(
            "https://github.com/" + re.escape(repo) + r"/issues/[1-9]\d*", body.issue
        ),
        "Issue must match the repository.",
        422,
    )
    require(
        body.agreed
        and now()
        < body.vote_by
        < body.fund_by
        < body.work_by
        < now() + 3 * 365 * 86400,
        "Review terms and use future deadlines in chronological order.",
        422,
    )
    require(
        len(set(body.council)) == 3 and all(db.get(Member, k) for k in body.council),
        "Select three different members.",
        422,
    )
    require(
        any(
            x.role != "Treasurer" and x.id not in body.council
            for x in db.scalars(select(Member))
        ),
        "Leave an eligible developer outside the council.",
        422,
    )
    t = Task(
        id=uid(),
        author=u,
        state="voting",
        repo=repo,
        criteria={f"C{k + 1}": v for k, v in enumerate(body.criteria)},
        target=zat(body.target),
        icon=secrets.randbelow(8),
        **body.model_dump(
            include={
                "title",
                "issue",
                "description",
                "council",
                "work_by",
                "fund_by",
                "window",
            }
        ),
    )
    db.add(t)
    db.flush()
    db.add(Round(task=t.id, seats=t.council, deadline=body.vote_by))
    d.event(db, t, "Proposal published · Voting open")
    db.commit()
    return {"id": t.id}


@app.post("/api/rounds/{rid}/votes")
def vote(db: DB, u: User, rid: str, body: Choice):
    r = find(db, Round, rid)
    require(u in r.seats, "Council members only.", 403)
    proof = d.preflight(r.task, r.sub) if r.sub and not r.closed else None
    t = d.active(db, r.task)
    r = d.lock(db, Round, rid)
    if r.sub:
        require(body.version == db.get(Submission, r.sub).head, "Mismatched version.")
        if not r.closed:
            d.fresh(db, t, proof)
    d.cast(db, t, r, u, body.choice)
    db.commit()
    return {"ok": True}


@app.post("/api/bounties/{tid}/review-rounds")
def reopen(db: DB, u: User, tid: str):
    treasurer(db, u)
    proof = d.preflight(tid)
    t = d.active(db, tid)
    require(t.state == "review_expired", "No expired review.")
    d.fresh(db, t, proof)
    db.add(
        Round(task=t.id, seats=t.council, sub=t.sub, deadline=now() + 3600 * t.window)
    )
    t.state = "review"
    d.event(db, t, "New review round opened")
    db.commit()
    return {"ok": True}


@app.get("/api/invoices/{iid}")
def own(db: DB, u: User, iid: str):
    i = find(db, Invoice, iid)
    require(i.user == u, "Private invoice.", 403)
    return views.invoice(i)


def key(db, req, u, body):
    return d.key_for(
        db, u, req.url.path, req.headers.get("idempotency-key"), body.model_dump_json()
    )


def issue(db, t, u, amount, addr, k, v=None):
    i = Invoice(
        id=uid(),
        user=u,
        task=t.id,
        purpose="review" if v else "funding",
        address=addr,
        amount=amount,
        sub=v.id if v else None,
        expires=min(now() + 1800, d.current(db, t).deadline if v else t.fund_by),
        state="pending",
    )
    k.resource = i.id
    db.add(i)
    db.commit()
    return views.invoice(i)


@app.post("/api/bounties/{tid}/contributions")
def contribute(db: DB, u: User, tid: str, body: Amount, req: Request):
    n = zat(body.amount)
    t = find(db, Task, tid)
    k = key(db, req, u, body)
    if k.resource:
        return own(db, u, k.resource)
    require(
        t.state == "funding" and n <= t.target - d.total(db, t),
        "Check remaining funding.",
    )
    db.rollback()
    addr = zcash.address("funding")
    t = d.active(db, tid)
    k = key(db, req, u, body)
    if k.resource:
        return own(db, u, k.resource)
    require(
        t.state == "funding" and n <= t.target - d.total(db, t),
        "Funding closed or amount too large.",
    )
    return issue(db, t, u, n, addr, k)


@app.post("/api/bounties/{tid}/applications")
def apply(db: DB, u: User, tid: str):
    t = d.active(db, tid)
    require(t.state == "open", "Applications are closed.")
    require(
        u not in t.council and db.get(Member, u).role != "Treasurer",
        "Cannot review your own work.",
        403,
    )
    db.add(Application(task=tid, user=u))
    d.event(db, t, "Application received")
    db.commit()
    return {"ok": True}


@app.post("/api/bounties/{tid}/assignment")
def assign(db: DB, u: User, tid: str, body: Assign):
    t = d.active(db, tid)
    treasurer(db, u)
    require(
        t.state == "open"
        and db.scalar(select(Application).filter_by(task=tid, user=body.user)),
        "Select an eligible applicant.",
    )
    t.developer = body.user
    t.state = "in_progress"
    d.event(db, t, "Developer assigned")
    db.commit()
    return {"ok": True}


@app.post("/api/bounties/{tid}/submissions")
def submit(db: DB, u: User, tid: str, body: Work):
    t = find(db, Task, tid)
    require(t.developer == u, "Assigned developer only.", 403)
    rev = t.sim_revision
    zcash.ready()
    zcash.validate(body.recipient)
    base, head, snap = github.snapshot(t.repo, body.pr, rev)
    t = d.active(db, tid)
    require(
        t.state in ("in_progress", "changes", "stale") and rev == t.sim_revision,
        "Submit a fresh version after a revision request.",
    )
    if t.sub:
        prev = db.get(Submission, t.sub)
        require(
            prev.recipient == body.recipient,
            "Beneficiary locked. Contact the treasurer for manual settlement.",
        )
        prev.stale = now()
    v = Submission(
        id=uid(),
        task=tid,
        pr=body.pr,
        base=base,
        head=head,
        recipient=body.recipient,
        snapshot=snap,
    )
    db.add(v)
    db.flush()
    db.add(Round(task=tid, sub=v.id, seats=t.council, deadline=now() + 3600 * t.window))
    t.sub = v.id
    t.state = "review"
    d.event(db, t, "Submitted commit " + head[:9] + " · Review open")
    db.commit()
    return {"id": v.id}


@app.get("/api/submissions/{sid}")
def sub(db: DB, u: Visitor, sid: str):
    v = find(db, Submission, sid)
    return views.submission(db, v, u, db.get(Task, v.task))


@app.get("/api/submissions/{sid}/review")
def report(db: DB, u: User, sid: str):
    return sub(db, u, sid)["review"]


@app.post("/api/submissions/{sid}/feedback")
def feedback(db: DB, u: User, sid: str, body: Note):
    t = db.get(Task, find(db, Submission, sid).task)
    require(u in t.council or u == t.developer, "Reviewers and developer only.", 403)
    d.event(db, t, db.get(Member, u).name + " · " + github.clean(body.message), sid)
    db.commit()
    return {"ok": True}


@app.post("/api/submissions/{sid}/review-invoice")
def purchase(db: DB, u: User, sid: str, body: Accept, req: Request):
    v = find(db, Submission, sid)
    require(
        body.head == v.head and body.consent and v.snapshot["files"],
        "Confirm the preview for this commit.",
        422,
    )
    k = key(db, req, u, body)
    if k.resource:
        return own(db, u, k.resource)
    tid = v.task
    db.rollback()
    require(d.overpay.enabled(), "Paid inference is disabled.", 503)
    if not SIM:
        require(
            d.overpay.available(),
            "Insufficient credits or invalid provider configuration.",
            503,
        )
    proof = d.preflight(tid, sid)
    addr = zcash.address("review")
    t = d.active(db, tid)
    k = key(db, req, u, body)
    if k.resource:
        return own(db, u, k.resource)
    require(t.state == "review", "Review closed.")
    v = d.fresh(db, t, proof)
    existing = db.scalar(
        select(Invoice).where(Invoice.sub == sid, Invoice.state != "expired")
    )
    if existing and existing.state == "pending" and existing.expires <= now():
        existing.state = "expired"
    elif existing:
        raise HTTPException(409, "Review already reserved.")
    d.budget(db)
    return issue(db, t, u, PRICE, addr, k, v)


@app.post("/api/bounties/{tid}/payouts")
def prepare(db: DB, u: User, tid: str, body: Accept, req: Request):
    treasurer(db, u)
    t = find(db, Task, tid)
    require(t.state == "authorized" and body.consent, "Approval required.")
    if not SIM:
        for invoice in db.scalars(
            select(Invoice).filter_by(task=tid, purpose="funding")
        ):
            if invoice.credited:
                require(
                    zcash.receipts(invoice)[1] >= invoice.credited,
                    "A contribution lost confirmations. Reconciliation required.",
                )
    height = zcash.spendable(t.target)
    proof = d.preflight(tid)
    t = d.active(db, tid)
    require(
        t.state == "authorized" and d.total(db, t) == t.target,
        "Funding or approval changed.",
    )
    v = d.fresh(db, t, proof)
    require(v.head == body.head, "Review the latest commit.")
    r = db.scalar(select(Round).filter_by(sub=v.id, outcome="authorized"))
    require(r and r.result["yes"] == 2, "Two approvals required.")
    k = key(db, req, u, body)
    p = db.scalar(select(Payout).filter_by(task=tid, state="prepared"))
    if not p:
        p = Payout(
            id=uid(),
            task=tid,
            sub=v.id,
            decision=r.id,
            recipient=v.recipient,
            amount=t.target,
            height=height,
            state="prepared",
        )
        db.add(p)
        d.event(db, t, "Payout prepared for " + v.head[:9])
    k.resource = p.id
    db.commit()
    return dict(id=p.id, recipient=p.recipient, amount=p.amount)


@app.post("/api/payouts/{pid}/record")
def record(db: DB, u: User, pid: str, body: Tx, req: Request):
    treasurer(db, u)
    t = d.active(db, find(db, Payout, pid).task)
    p = d.lock(db, Payout, pid)
    k = key(db, req, u, body)
    if k.resource:
        return {"id": k.resource}
    require(
        p.state == "prepared" and t.state == "authorized" and t.sub == p.sub,
        "Not available for payout.",
    )
    p.txid = body.txid
    p.state = "pending"
    t.state = "pending"
    k.resource = pid
    d.event(db, t, "Transfer recorded · Awaiting verification")
    db.commit()
    return {"id": p.id}


if SIM:

    @app.post("/api/sim/login")
    def choose(db: DB, body: Assign, req: Request, res: Response):
        find(db, Member, body.user)
        return login(db, body.user, res, req)

    @app.post("/api/sim/invoices/{iid}")
    def simulate(db: DB, u: User, iid: str):
        i = find(db, Invoice, iid)
        require(i.user == u, "Private invoice.", 403)
        if i.sub:
            proof = d.preflight(i.task, i.sub)
        t = d.active(db, i.task)
        i = d.lock(db, Invoice, iid)
        if i.sub and i.state == "pending":
            d.fresh(db, t, proof)
        d.reconcile(db, t, i, i.amount, i.amount)
        db.commit()
        return views.invoice(i)

    @app.post("/api/sim/revise/{tid}")
    def revise(db: DB, u: User, tid: str):
        t = d.active(db, tid)
        require(
            t.developer == u
            and t.sub
            and t.state in ("changes", "review", "authorized", "review_expired"),
            "Only the assigned developer can update this PR.",
            403,
        )
        t.sim_revision += 1
        d.invalidate(db, t)
        db.commit()
        return {"ok": True}
