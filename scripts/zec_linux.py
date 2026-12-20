"""Zcash testnet operator commands for Linux or WSL, with a native static zecd binary.

Linux counterpart of scripts/zec_mac.py. Differences: no Docker, each wallet runs as a
local zecd process bound to 127.0.0.1, and generated wallet passwords and recovery phrases
are written to mode-0600 files in ~/.zecbounty-testnet/secrets instead of the macOS Keychain.
Those files are test-coin secrets only. Never copy them into the project, Git or chat.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tarfile
import time
from decimal import Decimal
from pathlib import Path

import httpx

VERSION = "0.11.0-rc1"
BASE = Path.home() / ".zecbounty-testnet"
BIN = BASE / "bin" / "zecd"
SECRETS = BASE / "secrets"
OWNERS = ("sponsor", "treasury", "service", "developer")
PORTS = {
    "treasury-view": 18232,
    "service-view": 18233,
    "sponsor": 18234,
    "treasury": 18235,
    "developer": 18236,
}
SIGNERS = ("sponsor", "treasury", "developer")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def install():
    """Download the official release tarball and check it against the release SHA256SUMS."""
    if BIN.is_file():
        print("zecd уже установлен:", BIN)
        return
    BIN.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    api = f"https://api.github.com/repos/zecrocks/zecd/releases/tags/v{VERSION}"
    release = httpx.get(api, timeout=30, follow_redirects=True).json()
    assets = {a["name"]: a["browser_download_url"] for a in release.get("assets", [])}
    tarname = next((n for n in assets if n.endswith("linux-amd64.tar.gz")), None)
    require(tarname and "SHA256SUMS" in assets, "В релизе zecd нет сборки linux-amd64.")
    sums = httpx.get(assets["SHA256SUMS"], timeout=30, follow_redirects=True).text
    expected = next(
        (line.split()[0] for line in sums.splitlines() if line.strip().endswith(tarname)),
        None,
    )
    data = httpx.get(assets[tarname], timeout=300, follow_redirects=True).content
    require(
        expected and hashlib.sha256(data).hexdigest() == expected,
        "Контрольная сумма zecd не совпала. Установка остановлена.",
    )
    tmp = BIN.parent / tarname
    tmp.write_bytes(data)
    with tarfile.open(tmp) as tar:
        member = next(m for m in tar.getmembers() if m.isfile() and m.name.endswith("/zecd"))
        member.name = "zecd"
        tar.extract(member, BIN.parent, filter="data")
    tmp.unlink()
    BIN.chmod(0o700)
    print("zecd", VERSION, "установлен, SHA256 проверен")


def wallet_dir(name):
    path = BASE / name
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not path.is_symlink(), "Кошелёк не должен быть символьной ссылкой.")
    conf = path / "zecd.toml"
    if not conf.exists():
        # Several daemons share one host: disable the probe port that would collide.
        conf.write_text("[health]\nenabled = false\n")
    return path


def zecd(name, *args, data=None, capture=False, private=False):
    require(BIN.is_file(), "Сначала выполните install.")
    cmd = [str(BIN), "--datadir", str(wallet_dir(name)), "--testnet"]
    if args[0] != "chain-info":
        cmd += ["--server", "zecrocks"]
    # Never print the command line: it can carry a viewing key during import.
    result = subprocess.run(
        cmd + list(args),
        input=data,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.DEVNULL if private else None,
        check=False,
    )
    require(result.returncode == 0, f"zecd {args[0]} для {name} не завершился.")
    return result.stdout.strip() if capture else None


def probe():
    info = json.loads(zecd("probe", "chain-info", "--server", "zecrocks", "--json", capture=True))
    require(
        info["network"] == "test" and info["tip_height"] > 0 and info["suggested_birthday"] > 0,
        "Требуется рабочая сеть Testnet.",
    )
    print("Testnet OK · блок", info["tip_height"])
    return info["suggested_birthday"]


def exists(name):
    return (BASE / name / "default" / "keys.toml").is_file()


def store(name, kind, secret):
    SECRETS.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = SECRETS / f"{name}.{kind}"
    require(not path.exists(), f"{path} уже существует. Существующие секреты не перезаписываются.")
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(secret + "\n")


def create(name):
    password = secrets.token_urlsafe(32)
    store(name, "password", password)
    out = zecd(
        name, "init", "--wallet", "default", "--encrypt",
        data=password + "\n" + password + "\n", capture=True, private=True,
    )
    del password
    words = [
        line.strip() for line in out.splitlines()
        if re.fullmatch(r"[a-z]+(?: [a-z]+){23}", line.strip())
    ]
    require(len(words) == 1, f"{name}: не найдена фраза восстановления. Проверьте вывод вручную.")
    store(name, "recovery", words[0])
    print(name, "· пароль и 24 слова сохранены в", SECRETS, flush=True)


def setup_view(name):
    height = (BASE / (name + ".height")).read_text().strip()
    require(height.isdecimal() and int(height) > 0, "Проверьте высоту создания кошелька.")
    key = zecd(name, "export-ufvk", capture=True, private=True)
    require(key.startswith("uviewtest1") and len(key.split()) == 1, "Ожидался ключ просмотра Testnet.")
    zecd(name + "-view", "init", "--ufvk", key, "--birthday", height, private=True, capture=True)
    require(exists(name + "-view"), "Не удалось создать кошелёк наблюдения.")
    print(name + "-view", "создан")


def initialize():
    birthday = probe()
    for name in OWNERS:
        if exists(name):
            print(name, "уже создан")
        else:
            if name in ("treasury", "service"):
                (BASE / (name + ".height")).write_text(str(birthday))
            create(name)
            require(exists(name), "Не найден keys.toml.")
        if name in ("treasury", "service") and not exists(name + "-view"):
            setup_view(name)
    print("Готово. Следующий шаг — up.")


def pidfile(name):
    return BASE / name / "zecd.pid"


def running(name):
    try:
        pid = int(pidfile(name).read_text())
        os.kill(pid, 0)
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
        return pid if str(BIN).encode() in cmdline else None
    except (OSError, ValueError):
        return None


def up():
    for name in PORTS:
        if running(name):
            continue
        require(exists(name), "Сначала выполните init.")
        log = open(BASE / name / "zecd.log", "ab")
        proc = subprocess.Popen(
            [str(BIN), "--datadir", str(wallet_dir(name)), "--testnet", "--server", "zecrocks",
             "--rpcbind", "127.0.0.1", "--rpcport", str(PORTS[name])],
            stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
        )
        pidfile(name).write_text(str(proc.pid))
        print(name, "запускается на 127.0.0.1:%d" % PORTS[name])


def down():
    for name in PORTS:
        pid = running(name)
        if pid:
            os.kill(pid, signal.SIGTERM)
            for _ in range(60):
                if not running(name):
                    break
                time.sleep(0.5)
            print(name, "остановлен")


def rpc(name, method, *params, timeout=15):
    auth = (BASE / name / ".cookie").read_text().strip().split(":", 1)
    require(len(auth) == 2, "Проверьте RPC cookie.")
    response = httpx.post(
        f"http://127.0.0.1:{PORTS[name]}", auth=tuple(auth), trust_env=False, timeout=timeout,
        json={"jsonrpc": "1.0", "id": "local", "method": method, "params": params},
    )
    obj = json.loads(response.content, parse_float=Decimal)
    require(response.is_success and not obj.get("error"), f"{method} · ошибка RPC")
    return obj["result"]


def check(name):
    chain = rpc(name, "getblockchaininfo")
    wallet = rpc(name, "getwalletinfo")
    require(
        chain["chain"] == "test" and wallet["private_keys_enabled"] is (name in OWNERS),
        f"{name} · проверьте сеть и тип кошелька.",
    )
    return chain


def synced(chain):
    return chain["blocks"] > 0 and chain["blocks"] == chain["headers"] and chain["initialblockdownload"] is False


def address(name):
    require(synced(check(name)), "Дождитесь синхронизации и повторите команду.")
    addr = rpc(name, "getnewaddress", "", "orchard")
    info = rpc(name, "validateaddress", addr)
    require(
        addr.startswith("utest1") and info["isvalid"] and info["receiver_types"] == ["orchard"],
        "Получен неподходящий адрес.",
    )
    print(addr)


def status():
    for name in PORTS:
        try:
            chain = check(name)
            state = "ready" if synced(chain) else "syncing"
            print(
                name, state, f"{chain['blocks']}/{chain['headers']}",
                "available", format(rpc(name, "getbalance"), "f"),
                "pending", format(rpc(name, "getunconfirmedbalance"), "f"), "TAZ",
            )
        except (OSError, httpx.HTTPError, ValueError, KeyError, SystemExit):
            print(name, "недоступен" if not running(name) else "запускается или ошибка RPC")


def config():
    print("APP_MODE=testnet\nZCASH_NETWORK=testnet")
    for name in ("treasury-view", "service-view"):
        prefix = name.split("-")[0].upper()
        print(f"{prefix}_RPC_URL=http://127.0.0.1:{PORTS[name]}")
        print(f"{prefix}_RPC_FILE={BASE / name / '.cookie'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "probe", "init", "up", "status", "address", "config", "down"))
    parser.add_argument("wallet", nargs="?", choices=("sponsor", "treasury-view", "developer"))
    args = parser.parse_args()
    require(bool(args.wallet) == (args.action == "address"), "Пример: address sponsor")
    os.umask(0o077)
    BASE.mkdir(mode=0o700, exist_ok=True)
    require(not BASE.is_symlink(), "Используйте обычную папку для тестовых кошельков.")
    {
        "install": install, "probe": probe, "init": initialize, "up": up,
        "status": status, "config": config, "down": down,
    }.get(args.action, lambda: address(args.wallet))()


if __name__ == "__main__":
    try:
        main()
    except (OSError, httpx.HTTPError, ValueError, KeyError) as exc:
        sys.exit(f"Проверьте сеть и файлы кошельков ({type(exc).__name__}).")
