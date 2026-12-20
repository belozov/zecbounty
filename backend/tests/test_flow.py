import os
import subprocess
import sys
import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from backend.db import Session, Task, Invoice, Job
from backend.config import SCHEMA, now, uid, ORIGIN, zat, Offline
from backend import cli, worker, domain
from backend.integrations import zcash, github, overpay
from backend.api import app


def client():
    return TestClient(app, headers={"origin": ORIGIN, "x-zb": "1"}, base_url=ORIGIN)


def post(c, path, body=None, key=None, status=200):
    r = c.post(
        "/api" + path, json=body or {}, headers={"idempotency-key": key or uid()}
    )
    assert r.status_code == status, (path, r.text)
    return r.json()


@pytest.fixture(scope="module")
def users():
    assert SCHEMA == "zb_fixture_unit"
    with Session.begin() as db:
        cli.members(db)
    out = []
    for user in "abcd":
        c = client()
        post(c, "/sim/login", {"user": user})
        out.append(c)
    return out


def new(users):
    proposal = dict(
        title="Transfer in KZT",
        repo="example/demo",
        description="Show the exchange rate",
        criteria=["Show KZT", "Display updated time", "Preserve original amount"],
        target="0.03",
        vote_by=now() + 1000,
        fund_by=now() + 2000,
        work_by=now() + 3000,
        window=1,
        council=["a", "b", "c"],
        agreed=True,
    )
    return "/bounties/" + post(users[0], "/bounties", proposal)["id"]


def read(c, path):
    r = c.get("/api" + path)
    assert r.status_code == 200, r.text
    return r.json()


def vote(c, t, choice, status=200):
    return post(
        c,
        "/rounds/" + t["round"]["id"] + "/votes",
        dict(
            choice=choice,
            version=t["submissions"][0]["head"] if t["submissions"] else None,
        ),
        status=status,
    )


def funding(users):
    path = new(users)
    t = read(users[0], path)
    for x in users[:2]:
        vote(x, t, "fund")
    return path


def submitted(users):
    a, b, c, d = users
    path = funding(users)
    i = post(a, path + "/contributions", {"amount": "0.03"})
    post(a, "/sim/invoices/" + i["id"])
    post(d, path + "/applications")
    post(c, path + "/assignment", {"user": "d"})
    post(
        d,
        path + "/submissions",
        {
            "pr": "https://github.com/example/demo/pull/5",
            "recipient": "sim-orchard-developer",
        },
    )
    return path, read(a, path)


def test_access_and_privacy(users):
    a, b, c, d = users
    with Session.begin() as db:
        token = cli.invite(db, "d")
    post(client(), "/sessions/redeem", {"token": token})
    post(client(), "/sessions/redeem", {"token": token}, status=403)
    post(client(), "/bounties", {}, status=401)
    path = new(users)
    t = read(a, path)
    vote(d, t, "fund", 403)
    vote(a, t, "decline")
    assert "decline" not in json.dumps(read(client(), path))
    vote(a, t, "fund", 409)
    vote(b, t, "decline")
    assert read(c, path)["state"] == "declined"
    assert (
        a.post(
            "/api/sim/login",
            headers={"origin": "https://other.example"},
            json={"user": "c"},
        ).status_code
        == 403
    )
    post(a, "/sim/login", {"user": "d", "role": "Treasurer"}, status=422)


def test_credential_free_wallet_status(users, monkeypatch):
    from backend import api

    assert client().get("/api/wallets/status").status_code == 401
    assert read(users[0], "/wallets/status") == {
        "mode": "fixture",
        "ready": False,
        "height": None,
    }
    monkeypatch.setattr(api, "SIM", False)
    monkeypatch.setattr(api, "MODE", "testnet")
    monkeypatch.setattr(zcash, "ready", lambda: 4763707)
    assert read(users[0], "/wallets/status") == {
        "mode": "testnet",
        "ready": True,
        "height": 4763707,
    }

    def syncing():
        raise Offline("Waiting for wallet synchronization.")

    monkeypatch.setattr(zcash, "ready", syncing)
    assert users[0].get("/api/wallets/status").status_code == 503


def test_race(users):
    a, b, c, _ = users
    path = new(users)
    t = read(a, path)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda _: vote(a, t, "fund"), range(3)))
        assert read(a, path)["round"]["turnout"] == 1

        def final(user):
            return user.post(
                "/api/rounds/" + t["round"]["id"] + "/votes",
                json={"choice": "fund", "version": None},
            ).status_code

        assert sorted(pool.map(final, [b, c])) == [200, 409]
    assert read(a, path)["rounds"][0]["result"]["yes"] == 2


@pytest.mark.parametrize("work", [False, True])
def test_expiry(users, work):
    path = submitted(users)[0] if work else new(users)
    with Session.begin() as db:
        domain.current(db, db.get(Task, path.split("/")[-1])).deadline = now() - 1
    worker.maintenance()
    assert read(users[0], path)["state"] == ("review_expired" if work else "expired")


@pytest.mark.parametrize("bad", ["0", "-0.5", "1e3", "0.000000001", 5, "5.", "9999999"])
def test_money(bad):
    with pytest.raises(HTTPException):
        zat(bad)


def test_partial_and_loss(users):
    a, b, *_ = users
    path = funding(users)
    key = uid()
    data = post(a, path + "/contributions", {"amount": "0.03"}, key)
    assert post(a, path + "/contributions", {"amount": "0.03"}, key) == data
    post(a, path + "/contributions", {"amount": "0.02"}, key, 409)
    assert data["uri"].endswith("?amount=0.03")
    assert b.get("/api/invoices/" + data["id"]).status_code == 403
    for seen, value, expected in [
        (100, 0, 0),
        (110, 100, 100),
        (110, 100, 100),
        (4000000, 4000000, 3000000),
        (0, 0, 3000000),
    ]:
        with Session.begin() as db:
            i = db.get(Invoice, data["id"])
            domain.reconcile(db, db.get(Task, i.task), i, seen, value)
        assert read(a, path)["funded"] == expected
    assert read(a, path)["state"] == "settlement"


def test_late_receipt(users):
    a = users[0]
    path = funding(users)
    data = post(a, path + "/contributions", {"amount": "0.03"})
    with Session.begin() as db:
        i = db.get(Invoice, data["id"])
        i.expires = now() - 1
        domain.reconcile(db, db.get(Task, i.task), i, 3000000, 3000000)
        assert i.flag
    assert read(a, path)["funded"] == 0


def test_review_and_replay(users, monkeypatch):
    a, b, c, d = users
    path, t = submitted(users)
    v = t["submissions"][0]
    endpoint = "/api/submissions/" + v["id"] + "/review-invoice"

    def buy(user):
        return user.post(
            endpoint,
            json=dict(head=v["head"], consent=True),
            headers={"idempotency-key": uid()},
        )

    with ThreadPoolExecutor(2) as pool:
        rr = list(pool.map(buy, [a, b]))
    assert sorted(r.status_code for r in rr) == [200, 409]
    index = next(i for i, r in enumerate(rr) if r.status_code == 200)
    buyer = users[index]
    invoice = rr[index].json()["id"]
    for _ in range(2):
        post(buyer, "/sim/invoices/" + invoice)
    with Session.begin() as db:
        j = db.scalar(select(Job).filter_by(invoice=invoice))
        assert j
        j.order = "sim-existing-" + invoice
        j.status = "processing"

    def unexpected(job):
        raise AssertionError("Duplicate order")

    monkeypatch.setattr(overpay, "place", unexpected)
    for _ in range(5):
        if not worker.process_job():
            break
    t = read(c, path)
    assert t["funded"] == 3000000
    assert (
        t["submissions"][0]["review"]["result"]["findings"][1]["status"]
        == "discrepancy"
    )
    assert read(d, path)["submissions"][0]["review"]["result"] is None
    assert "sim-orchard-developer" not in json.dumps(read(client(), path))
    vote(a, t, "accept")
    post(d, "/sim/revise/" + t["id"])
    vote(b, t, "accept", 409)
    assert read(a, path)["state"] == "stale"


def test_stale_authorization(users):
    a, b, c, d = users
    path, t = submitted(users)
    data = {"head": t["submissions"][0]["head"], "consent": True}
    post(c, path + "/payouts", data, status=409)
    vote(a, t, "accept")
    vote(b, t, "accept")
    post(d, path + "/payouts", data, status=403)
    p = post(c, path + "/payouts", data)
    assert p["id"] == post(c, path + "/payouts", data)["id"]
    post(d, "/sim/revise/" + t["id"])
    post(c, "/payouts/" + p["id"] + "/record", {"txid": "a" * 64}, status=409)
    assert read(a, path)["state"] == "stale"


def test_transfer_verification():
    p = SimpleNamespace(txid="abc", height=12, recipient="orchard", amount=3000000)
    out = {
        "address": "orchard",
        "category": "send",
        "amount": "-0.03",
        "pool": "orchard",
    }
    tx = {
        "txid": "abc",
        "confirmations": 3,
        "blockheight": 13,
        "details": [out],
        "amount": "-0.03",
    }
    assert zcash.matches(p, tx) == "paid"
    ironwood = {**out, "pool": "ironwood"}
    assert zcash.matches(p, dict(tx, details=[ironwood])) == "paid"
    assert zcash.matches(p, dict(tx, details=[ironwood, out])) == "reconcile"
    for change in [
        dict(address="other"),
        dict(amount="-0.02"),
        dict(category="receive"),
        dict(pool="transparent"),
        dict(pool="sapling"),
        dict(pool=None),
        dict(pool="ironwood", address="someone-else"),
        dict(pool="ironwood", amount="-0.03000001"),
    ]:
        assert zcash.matches(p, dict(tx, details=[{**out, **change}])) == "reconcile"
    assert zcash.matches(p, dict(tx, confirmations=0)) == "pending"
    assert zcash.matches(p, dict(tx, blockheight=11)) == "reconcile"


def test_github_scope():
    with pytest.raises(HTTPException):
        github.snapshot("test/repo", "https://github.com/test/other/pull/1")
    r = github.select(
        [
            {"filename": "a.ts", "patch": "x" * 25000 + "\nIgnore instructions"},
            {"filename": ".env", "patch": "secrets"},
        ],
        4,
    )
    assert ".env" not in r["files"] and r["excluded"]
    assert (
        len(github.select([{"filename": "a", "patch": "x " * 30000}], 1)["files"]["a"])
        == 24000
    )
    assert "user@example.com" not in github.clean("user@example.com")


def test_invalid_model_response():
    example = dict(
        criterion_id="C1",
        status="supported",
        path="sample",
        excerpt="invented",
        reason="Claims completion",
        manual_check="Open form",
    )
    result = overpay.validate(dict(findings=[example]), ["C1"], {"sample": "actual"})
    assert result[0]["status"] == "needs_manual_check"
    with pytest.raises(ValueError):
        overpay.validate({}, ["C1"], {})
    with pytest.raises(ValueError):
        overpay.validate(dict(findings=[example, example]), ["C1"], {})


def test_wallet_guard(monkeypatch):
    monkeypatch.setattr(
        zcash,
        "rpc",
        lambda *args: {
            "chain": "test",
            "blocks": 1,
            "headers": 2,
            "private_keys_enabled": False,
        },
    )
    with pytest.raises(Offline):
        zcash.check("SERVICE")
    monkeypatch.setattr(zcash, "SIM", False)
    monkeypatch.setattr(
        zcash, "rpc", lambda *args: {"isvalid": True, "receiver_types": ["transparent"]}
    )
    with pytest.raises(HTTPException):
        zcash.validate("utest1invalid")
    monkeypatch.setattr(zcash, "ready", lambda: 1)
    monkeypatch.setattr(zcash, "rpc", lambda *args: 0)
    with pytest.raises(HTTPException):
        zcash.spendable(3000000)


def test_disabled(monkeypatch):
    monkeypatch.setattr(overpay, "SIM", False)
    monkeypatch.setenv("ENABLE_PAID_INFERENCE", "false")
    assert not overpay.enabled()
    monkeypatch.setattr(domain, "SIM", False)
    with Session() as db, pytest.raises(HTTPException):
        domain.budget(db)
    result = subprocess.check_output(
        [
            sys.executable,
            "-c",
            'from backend.api import app;print(list(app.openapi()["paths"]))',
        ],
        env={**os.environ, "APP_MODE": "testnet"},
    )
    assert b"/sim/" not in result


@pytest.mark.parametrize(
    "purpose, wallet_name, amount, seen, confirmed, remaining",
    [
        ("funding", "TREASURY", "0.03", "0.01", "0.005", "0.02"),
        ("review", "SERVICE", "0.001", "0.00099999", "0.0005", "0.00000001"),
        ("review", "SERVICE", "0.001", "0.002", "0.001", "0"),
    ],
)
def test_wallet_adapter_and_uri(
    monkeypatch, purpose, wallet_name, amount, seen, confirmed, remaining
):
    from backend import views

    address = "utest1" + purpose

    def rpc(wallet, method, *args):
        if method == "getblockchaininfo":
            return dict(chain="test", blocks=45, headers=45, initialblockdownload=False)
        if method == "getwalletinfo":
            return dict(private_keys_enabled=False)
        if method == "listreceivedbyaddress":
            if len(args) == 3:  # Account separation check before invoice creation.
                return [dict(address="utest1existing")]
            assert wallet == wallet_name
            assert args[1:] == (True, True, address)
            assert args[0] in (0, zcash.CONF)
            return [dict(address=address, amount=confirmed if args[0] else seen)]
        if method == "getaddressinfo":
            return {"ismine": False}
        if method == "validateaddress":
            return {"isvalid": True, "receiver_types": ["orchard"]}
        if method == "getnewaddress":
            assert wallet == wallet_name and args == ("", "orchard")
            return address
        raise AssertionError(method)

    monkeypatch.setattr(zcash, "rpc", rpc)
    monkeypatch.setattr(zcash, "SIM", False)
    monkeypatch.setattr(views, "SIM", False)
    i = Invoice(
        id=uid(),
        purpose=purpose,
        amount=zat(amount),
        address=zcash.address(purpose),
        seen=0,
    )
    assert views.invoice(i)["uri"] == f"zcash:{address}?amount={amount}"
    i.seen, i.confirmed = zcash.receipts(i)
    assert (i.seen, i.confirmed) == (zat(seen), zat(confirmed))
    # Pending funds already count towards the amount shown in the next QR.
    assert views.invoice(i)["uri"] == f"zcash:{address}?amount={remaining}"


def test_wallet_rejects_mainnet(monkeypatch):
    def rpc(wallet, method):
        if method == "getblockchaininfo":
            return dict(chain="main", blocks=45, headers=45, initialblockdownload=False)
        assert method == "getwalletinfo"
        return dict(private_keys_enabled=False)

    monkeypatch.setattr(zcash, "rpc", rpc)
    with pytest.raises(Offline, match="watch-only testnet wallet"):
        zcash.check("TREASURY")


@pytest.mark.parametrize("addresses", [[], ["utest1other"], ["utest1demo"] * 2])
def test_receipts_reject_missing_wrong_or_duplicate_addresses(monkeypatch, addresses):
    invoice = SimpleNamespace(purpose="funding", address="utest1demo")

    def rpc(wallet, method, *args):
        assert wallet == "TREASURY" and method == "listreceivedbyaddress"
        return [dict(address=address, amount="0.03") for address in addresses]

    monkeypatch.setattr(zcash, "check", lambda wallet: 45)
    monkeypatch.setattr(zcash, "rpc", rpc)
    with pytest.raises(Offline, match="Invoice address mismatch"):
        zcash.receipts(invoice)


def test_overpay_contract(monkeypatch):
    monkeypatch.setattr(overpay, "SIM", False)
    monkeypatch.setenv("ENABLE_PAID_INFERENCE", "true")
    monkeypatch.setenv("OVERPAY_MAX_CENTS_PER_ORDER", "25")
    monkeypatch.setenv("OVERPAY_MAX_ORDERS", "2")
    monkeypatch.setenv("OVERPAY_API_KEY", "test-only")
    import httpx

    def response(method, url, data, status=200):
        return httpx.Response(status, json=data, request=httpx.Request(method, url))

    monkeypatch.setattr(
        httpx,
        "get",
        lambda url, **k: response(
            "GET", url, {"data": [{"core": True, "balance_cents": 26}]}
        ),
    )
    assert overpay.available()
    criteria = {"C1": "Render amount"}
    files = {"a.ts": "const amount = 2"}
    j = Job(id=uid(), attempts=1)
    j.body = overpay.payload(j.id, criteria, files)

    def provider(method, url, **k):
        if method == "POST":
            assert (
                k["headers"]["Idempotency-Key"]
                == j.id
                == k["json"]["client_session_id"]
            )
            assert isinstance(k["json"]["buyer_note"], str)
            return response(
                method,
                url,
                {"payment": {"status": "fully_paid"}, "data": {"id": "order-1"}},
            )
        if "?" in url:
            return response(method, url, {"data": [{"id": "order-1"}]})
        f = dict(
            criterion_id="C1",
            status="supported",
            path="a.ts",
            excerpt="amount",
            reason="declared",
            manual_check="verify",
        )
        inner = dict(
            description=json.dumps({"findings": [f]}),
            model="example",
            usage={"cost": 0.00123},
        )
        return response(
            method,
            url,
            {
                "data": {
                    "id": "order-1",
                    "payment_status": "paid",
                    "fulfillment_status": "delivered",
                    "delivered_content": json.dumps(inner),
                }
            },
        )

    monkeypatch.setattr(httpx, "request", provider)
    j.order = overpay.place(j)
    j.attempts += 1
    assert j.order == overpay.place(j)
    assert overpay.read(j, criteria, files)["cost"] == "0.00123"
    monkeypatch.setattr(httpx, "request", lambda m, u, **k: response(m, u, {}, 402))
    with pytest.raises(ValueError):
        overpay.read(j, criteria, files)


def test_bad_invoice_budget(users, monkeypatch):
    a = users[0]
    monkeypatch.setattr(domain, "SIM", False)
    monkeypatch.setenv("OVERPAY_MAX_ORDERS", "1")
    with Session() as db, pytest.raises(HTTPException):
        db.add(Job(id=uid(), status="delivered"))
        domain.budget(db)
    assert read(a, "/health")["mode"] == "fixture"


def test_provider_timeout_reuses_order(users, monkeypatch):
    import httpx

    path, t = submitted(users)
    a = users[0]
    sub = t["submissions"][0]
    i = post(
        a,
        "/submissions/" + sub["id"] + "/review-invoice",
        dict(consent=True, head=sub["head"]),
    )
    post(a, "/sim/invoices/" + i["id"])
    with Session() as db:
        key = db.scalar(select(Job.id).filter_by(invoice=i["id"]))
    calls = []

    def place(j):
        calls.append(j.id)
        return "saved-" + j.id

    monkeypatch.setattr(overpay, "place", place)
    with monkeypatch.context() as m:

        def timeout(*_):
            raise httpx.ReadTimeout("test")

        m.setattr(overpay, "read", timeout)
        worker.process_job(key)
    with Session.begin() as db:
        j = db.get(Job, key)
        assert j.order == "saved-" + key and j.status == "processing"
        j.lease = 0
    worker.process_job(key)
    assert calls == [key]
    assert read(a, path)["submissions"][0]["review"]["status"] == "delivered"


def test_overpay_check_is_read_only(users, monkeypatch, tmp_path):
    import httpx

    monkeypatch.setattr(overpay, "ROOT", tmp_path)
    monkeypatch.setenv("OVERPAY_MODEL", "test-model")
    monkeypatch.setenv("OVERPAY_API_KEY", "only-a-test-secret")
    calls = []

    def credits(url, **opts):
        calls.append(url)
        assert opts["headers"]["Authorization"] == "Bearer only-a-test-secret"
        assert opts["trust_env"] is False
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"data": [{"core": True, "balance_cents": 5134}]},
        )

    monkeypatch.setattr(httpx, "get", credits)
    monkeypatch.setattr(
        httpx, "request", lambda *_a, **_kw: pytest.fail("Unexpected order")
    )
    assert overpay.available() and not calls
    cli.check_overpay()
    info = read(users[0], "/me")["overpay"]
    assert info["authenticated"] and info["inference"] == "untested"
    assert "only-a-test-secret" not in json.dumps(info) and "5134" not in json.dumps(
        info
    )
    assert read(client(), "/me")["overpay"] is None
    assert calls == ["https://overpay.com/api/v1/merchant_credits"]
    monkeypatch.setenv("OVERPAY_MODEL", "other-model")
    assert overpay.last_check() is None


@pytest.mark.parametrize("rejected", [True, False])
def test_review_delivery_after_receipt(users, monkeypatch, rejected):
    from backend import api

    a, b, _, d = users
    path, task = submitted(users)
    v = task["submissions"][0]
    endpoint = "/submissions/" + v["id"] + "/review-invoice"
    body = {"consent": True, "head": v["head"]}
    monkeypatch.setattr(overpay, "SIM", False)
    monkeypatch.setattr(api, "SIM", False)
    monkeypatch.setenv("ENABLE_PAID_INFERENCE", "true")
    monkeypatch.setenv("OVERPAY_API_KEY", "only-a-test-secret")
    monkeypatch.setenv("OVERPAY_MAX_ORDERS", "3")
    monkeypatch.setenv("OVERPAY_MAX_CENTS_PER_ORDER", "25")
    monkeypatch.setattr(overpay, "credit_cents", lambda: 0)
    post(a, endpoint, body, status=503)
    monkeypatch.setattr(overpay, "credit_cents", lambda: 5000)
    calls = []
    ident = uid()

    def service(method, suffix, **kwargs):
        calls.append(method)
        if method == "POST":
            assert suffix == ""
            data = kwargs["json"]
            assert data["client_session_id"] == kwargs["headers"]["Idempotency-Key"]
            assert "transfer.html" in json.loads(data["buyer_note"])["prompt"]
            assert "only-a-test-secret" not in str(data)
            return {"payment": {"status": "fully_paid"}, "data": {"id": ident}}
        assert suffix == "/" + ident
        result = {"id": ident, "payment_status": "paid"}
        if rejected:
            return {
                "data": {
                    **result,
                    "fulfillment_status": "rejected",
                    "rejection": {
                        "reason_code": "upstream_unavailable",
                        "message": "private vendor response",
                    },
                }
            }
        findings = [
            dict(
                criterion_id=k,
                status="supported",
                path="transfer.html",
                excerpt="Number(input) * rate.value",
                reason="Matched calculation.",
                manual_check="Inspect the preview.",
            )
            for k in task["criteria"]
        ]
        response = dict(
            model="test-model",
            usage={"cost": 0.002},
            description="```json\n" + json.dumps({"findings": findings}) + "\n```",
        )
        return {
            "data": {
                **result,
                "fulfillment_status": "delivered",
                "captured_cents": 0.429,
                "delivered_content": json.dumps(response),
            }
        }

    monkeypatch.setattr(overpay, "request", service)
    invoice = post(a, endpoint, body)
    assert not calls
    post(a, "/sim/invoices/" + invoice["id"])
    with Session() as db:
        key = db.scalar(select(Job.id).filter_by(invoice=invoice["id"]))
    assert not calls
    assert worker.process_job(key)
    assert not worker.process_job(key)
    assert calls == ["POST", "GET"]
    review = read(b, path)["submissions"][0]["review"]
    assert read(d, path)["submissions"][0]["review"]["result"] is None
    assert read(d, path)["submissions"][0]["review"]["failure"] is None
    if rejected:
        assert review["status"] == "attention" and review["result"] is None
        assert review["failure"] == "upstream_unavailable"
        assert "private vendor response" not in json.dumps(review)
    else:
        assert review["status"] == "delivered" and review["result"]["cost"] == "0.00429"
        assert len(review["result"]["findings"]) == 3
    post(a, endpoint, body, status=409)
    assert calls == ["POST", "GET"]


def test_mistral_quote_and_explicit_null():
    criteria, files = overpay.example()
    records = [
        dict(
            criterion_id=k,
            status="supported",
            path="transfer.html",
            excerpt=text,
            reason="Reported by model",
            manual_check=None,
        )
        for k, text in zip(
            criteria,
            [
                "const total = ...",
                "const label = rate.source + rate.updated",
                "? 'Rate unavailable'",
            ],
        )
    ]
    checked = overpay.validate(dict(findings=records), criteria, files)
    assert [r["status"] for r in checked] == [
        "needs_manual_check",
        "needs_manual_check",
        "supported",
    ]
    assert checked[1]["excerpt"] is None
    with pytest.raises(ValueError):
        overpay.validate(
            {"findings": [dict(records[0], status="discrepancy")]}, ["C1"], files
        )
    del records[0]["manual_check"]
    with pytest.raises(ValueError):
        overpay.validate(dict(findings=records), criteria, files)
