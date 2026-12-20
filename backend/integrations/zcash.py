from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse
import httpx, json
from ..config import env, require, SIM, CONF, Offline, uid, RESERVE


def rpc(wallet, method, *args):
    url = env(wallet + "_RPC_URL", "")
    file = env(wallet + "_RPC_FILE", "")
    if (
        urlparse(url).hostname
        not in ("127.0.0.1", "localhost", "::1", "host.docker.internal")
        or not file
    ):
        raise Offline("Configure local testnet RPC URLs and credential files.")
    try:
        username, password = Path(file).read_text().strip().split(":", 1)
        resp = httpx.post(
            url,
            json={"jsonrpc": "1.0", "id": "zb", "method": method, "params": list(args)},
            auth=(username, password),
            timeout=5,
            trust_env=False,
        )
        resp.raise_for_status()
        data = json.loads(resp.content, parse_float=Decimal)
        if data.get("error") or data.get("result") is None:
            raise ValueError()
        return data["result"]
    except (OSError, ValueError, httpx.HTTPError, TypeError):
        raise Offline(
            "Wallet RPC unavailable. Check credentials, sync and method support."
        ) from None


def check(wallet):
    c = rpc(wallet, "getblockchaininfo")
    w = rpc(wallet, "getwalletinfo")
    if (
        c.get("chain") not in ("test", "testnet")
        or w.get("private_keys_enabled") is not False
    ):
        raise Offline("A watch-only testnet wallet is required.")
    if (
        c.get("initialblockdownload") is not False
        or not c.get("blocks")
        or c["blocks"] != c.get("headers")
    ):
        raise Offline("Waiting for wallet synchronization.")
    return c["blocks"]


def ready():
    if SIM:
        return 1
    height = check("TREASURY")
    check("SERVICE")
    # Check an existing diversified address without exposing a new address in doctor.
    for wallet, other in (("TREASURY", "SERVICE"), ("SERVICE", "TREASURY")):
        rows = rpc(wallet, "listreceivedbyaddress", 0, True, True)
        for row in rows:
            addr = row["address"]
            if addr.startswith("utest1"):
                if rpc(other, "getaddressinfo", addr).get("ismine") is not False:
                    raise Offline("Use two distinct watch-only accounts.")
                return height
    raise Offline("Generate an initial Orchard address on the treasury watch wallet.")


def validate(addr, receiving=False):
    if SIM:
        require(
            addr.startswith("sim-orchard-") and len(addr) > 12,
            "Use the simulation address.",
            422,
        )
        return
    data = rpc("TREASURY", "validateaddress", addr)
    require(
        data.get("isvalid")
        and data.get("receiver_types") == ["orchard"]
        and addr.startswith("utest1"),
        "Use an Orchard-only testnet address.",
        422,
    )
    if not receiving:
        for wallet in ("TREASURY", "SERVICE"):
            require(
                rpc(wallet, "getaddressinfo", addr).get("ismine") is False,
                "Use an independent developer account.",
                422,
            )


def wallet(i):
    return "TREASURY" if i.purpose == "funding" else "SERVICE"


def address(purpose):
    if SIM:
        return "sim-orchard-" + uid()
    ready()
    addr = rpc(
        "TREASURY" if purpose == "funding" else "SERVICE",
        "getnewaddress",
        "",
        "orchard",
    )
    validate(addr, True)
    return addr


def to_zat(x):
    n = Decimal(str(x)) * 100000000
    if n != int(n):
        raise Offline("Invalid wallet precision.")
    return int(n)


def receipts(i):
    check(wallet(i))

    def total(n):
        rows = rpc(wallet(i), "listreceivedbyaddress", n, True, True, i.address)
        if len(rows) != 1 or rows[0]["address"] != i.address:
            raise Offline("Invoice address mismatch.")
        return to_zat(rows[0]["amount"])

    confirmed = total(CONF)
    return max(confirmed, total(0)), confirmed


def spendable(amount):
    h = ready()
    if not SIM:
        require(
            to_zat(rpc("TREASURY", "getbalance")) >= amount + RESERVE,
            "Insufficient spendable balance including the fee reserve.",
        )
    return h


def matches(p, tx):
    if (
        tx.get("txid") != p.txid
        or tx.get("walletconflicts")
        or tx.get("confirmations", 0) < 0
    ):
        return "reconcile"
    if tx.get("confirmations", 0) < CONF:
        return "pending"
    out = [x for x in tx.get("details", []) if x["category"] == "send"]
    valid = (
        len(out) == 1
        and tx.get("blockheight", 0) > p.height
        # Ironwood notes use the same Orchard receiver (zecd gettransaction).
        and out[0].get("pool") in ("orchard", "ironwood")
        and out[0].get("address") == p.recipient
        and not out[0].get("abandoned")
        and to_zat(out[0]["amount"]) == -p.amount
        and to_zat(tx.get("amount", 0)) == -p.amount
    )
    return "paid" if valid else "reconcile"


def verify(p):
    if SIM:
        return matches(
            p,
            {
                "confirmations": CONF,
                "txid": p.txid,
                "blockheight": 2,
                "amount": -Decimal(p.amount) / 100000000,
                "details": [
                    {
                        "category": "send",
                        "amount": -Decimal(p.amount) / 100000000,
                        "address": p.recipient,
                        "pool": "orchard",
                    }
                ],
            },
        )
    check("TREASURY")
    return matches(p, rpc("TREASURY", "gettransaction", p.txid))
