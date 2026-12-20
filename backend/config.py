import os, time, uuid, hashlib, hmac
from pathlib import Path
from dotenv import load_dotenv
from fastapi import HTTPException
from decimal import Decimal
import re

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
env = os.environ.get
MODE = env("APP_MODE", "fixture")
SIM = MODE == "fixture"
SECRET = env("SESSION_SECRET", "")
ORIGIN = env("APP_ORIGIN", "http://localhost:3010").rstrip("/")
DB = env("DATABASE_URL", "")
SCHEMA = "zb_" + MODE + ({"1": "_checks", "unit": "_unit"}.get(env("ZB_TEST"), ""))
PRICE = int(env("REVIEW_PRICE_ZAT", "100000"))
CONF = int(env("MIN_CONFIRMATIONS", "1"))
RESERVE = int(env("FEE_RESERVE_ZAT", "30000"))
if (
    MODE not in ("fixture", "testnet")
    or env("ZCASH_NETWORK", "testnet") != "testnet"
    or min(PRICE, CONF, RESERVE) <= 0
    or len(SECRET) < 32
):
    raise RuntimeError(
        "Invalid mode, network, prices, confirmations or secret. See .env.example."
    )


def now():
    return int(time.time())


def uid():
    return str(uuid.uuid4())


def digest(t):
    return hmac.new(SECRET.encode(), t.encode(), hashlib.sha256).hexdigest()


def require(ok, msg, code=409):
    if not ok:
        raise HTTPException(code, msg)


def zat(s):
    require(
        isinstance(s, str)
        and re.fullmatch(r"(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,8})?", s),
        "Enter a decimal amount with up to eight places.",
        422,
    )
    v = int(Decimal(s) * 100000000)
    require(0 < v <= 1000000000000, "Amount outside the allowed range.", 422)
    return v


def coin(n):
    return f"{Decimal(n) / 100000000:.8f}".rstrip("0").rstrip(".")


class Offline(Exception):
    pass
