"""Standalone Zcash testnet operator commands for a private Mac. See docs/zcash-mac.ru.md."""

import argparse
import getpass
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import httpx

IMAGE = "ghcr.io/zecrocks/zecd:0.11.0-rc1"
BASE = Path.home() / ".zecbounty-testnet"
OWNERS = ("sponsor", "treasury", "service", "developer")
PORTS = {
    "treasury-view": 18232,
    "service-view": 18233,
    "sponsor": 18234,
    "treasury": 18235,
    "developer": 18236,
}
PREFIX = "zb-testnet-"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def docker(*args, capture=False, data=None, private=False):
    # Never print subprocess arguments, which can include a viewing key during import.
    result = subprocess.run(
        ["docker", *args],
        check=False,
        input=data,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.DEVNULL if private else None,
    )
    require(
        result.returncode == 0,
        "Команда Docker не завершилась. Проверьте Docker Desktop, сеть и каталоги кошельков.",
    )
    return result.stdout.strip() if capture else None


def zecd(name, *args, daemon=False, **options):
    path = BASE / name
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not path.is_symlink(), "Кошелёк не должен быть символьной ссылкой.")
    flags = [
        "--rm",
        "--log-driver",
        "none",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "-v",
        f"{path}:/data",
    ]
    if daemon:
        flags += ["-d", "--name", PREFIX + name, "-p", f"127.0.0.1:{PORTS[name]}:18232"]
    elif options.get("data") is not None:
        flags += ["-i"]
    docker_args = ["--datadir", "/data", "--testnet"]
    if args[0] != "chain-info":
        docker_args += ["--server", "zecrocks"]
    return docker("run", *flags, IMAGE, *docker_args, *args, **options)


def probe():
    info = json.loads(
        zecd("probe", "chain-info", "--server", "zecrocks", "--json", capture=True)
    )
    require(
        info["network"] == "test"
        and info["tip_height"] > 0
        and info["suggested_birthday"] > 0,
        "Требуется рабочая сеть Testnet.",
    )
    print("Testnet OK · блок", info["tip_height"])
    return info["suggested_birthday"]


def exists(name):
    return (BASE / name / "default" / "keys.toml").is_file()


def keychain_init(name, helper):
    """Create fresh Testnet secrets locally. No reading or replacing existing items."""
    batch = secrets.token_hex(4)

    def store(kind, secret):
        status = subprocess.run(
            [helper, name, kind, batch],
            input=secret.encode("ascii"),
            stdout=subprocess.DEVNULL,
            check=False,
        )
        require(
            status.returncode == 0, f"Keychain: не удалось сохранить {kind} для {name}."
        )

    password = secrets.token_urlsafe(32)
    store("Password", password)
    result = zecd(
        name,
        "init",
        "--wallet",
        "default",
        "--encrypt",
        data=password + "\n" + password + "\n",
        capture=True,
        private=True,
    )
    del password
    words = [
        line.strip()
        for line in result.splitlines()
        if re.fullmatch(r"[a-z]+(?: [a-z]+){23}", line.strip())
    ]
    require(
        len(words) == 1, f"{name}: проверьте сохранение резервной копии до пополнения."
    )
    store("Recovery", words[0])
    (BASE / name / "keychain-id").write_text(batch)
    print(name, "· пароль и 24 слова сохранены в Связке ключей", flush=True)


def initialize(helper=None):
    if helper is None:
        require(
            sys.stdin.isatty() and sys.stdout.isatty() and sys.stderr.isatty(),
            "Создавайте кошельки в личном терминале без записи экрана и перенаправлений.",
        )
    birthday = probe()
    for name in OWNERS:
        require(not (BASE / name).is_symlink(), "Проверьте каталог кошелька.")
        if exists(name):
            print(name, "уже создан")
        else:
            if name in ("treasury", "service"):
                (BASE / (name + ".height")).write_text(str(birthday))
            if helper is None:
                interactive_init(name)
            else:
                keychain_init(name, helper)
            require(exists(name), "Не найден keys.toml. Проверьте каталог кошелька.")
        if name in ("treasury", "service") and not exists(name + "-view"):
            setup_view(name)
    print("Готово. Следующий шаг — up.")


def interactive_init(name):
    print(
        f"\n{name} · Новый тестовый кошелёк. Сохраните 24 слова отдельно и никому их не передавайте."
    )
    pw = getpass.getpass("Новый пароль (от 12 символов): ")
    require(
        len(pw) >= 12 and pw == getpass.getpass("Повторите пароль: "),
        "Проверьте пароль.",
    )
    zecd(
        name,
        "init",
        "--wallet",
        "default",
        "--encrypt",
        data=pw + "\n" + pw + "\n",
    )
    del pw
    input(f"Сохраните слова и пароль для {name}, затем нажмите Enter. ")


def setup_view(name):
    # Use a height from before creation, even if the operator resumed the setup later.
    height = (BASE / (name + ".height")).read_text().strip()
    require(
        height.isdecimal() and int(height) > 0,
        "Проверьте высоту создания кошелька.",
    )
    key = zecd(name, "export-ufvk", capture=True, private=True)
    require(
        key.startswith("uviewtest1") and len(key.split()) == 1,
        "Ожидался ключ просмотра Testnet.",
    )
    zecd(
        name + "-view",
        "init",
        "--ufvk",
        key,
        "--birthday",
        height,
        private=True,
        capture=True,
    )
    require(exists(name + "-view"), "Не удалось создать кошелёк наблюдения.")
    print(name + "-view", "создан")


def containers():
    return set(docker("ps", "--format", "{{.Names}}", capture=True).splitlines())


def rpc(name, method, *params, timeout=15):
    auth = (BASE / name / ".cookie").read_text().strip().split(":", 1)
    require(len(auth) == 2, "Проверьте RPC cookie.")
    response = httpx.post(
        f"http://127.0.0.1:{PORTS[name]}",
        auth=tuple(auth),
        trust_env=False,
        timeout=timeout,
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
    return (
        chain["blocks"] > 0
        and chain["blocks"] == chain["headers"]
        and chain["initialblockdownload"] is False
    )


def address(name):
    require(synced(check(name)), "Дождитесь синхронизации и повторите команду.")
    addr = rpc(name, "getnewaddress", "", "orchard")
    info = rpc(name, "validateaddress", addr)
    require(
        addr.startswith("utest1")
        and info["isvalid"]
        and info["receiver_types"] == ["orchard"],
        "Получен неподходящий адрес.",
    )
    print(addr)


def config():
    # Keep the operator's explicit Overpay setting from .env.
    print("APP_MODE=testnet\nZCASH_NETWORK=testnet")
    for name in ("treasury-view", "service-view"):
        prefix = name.split("-")[0].upper()
        print(f"{prefix}_RPC_URL=http://127.0.0.1:{PORTS[name]}")
        print(f"{prefix}_RPC_FILE={BASE / name / '.cookie'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "probe",
            "init",
            "init-keychain",
            "up",
            "status",
            "address",
            "config",
            "down",
        ),
    )
    parser.add_argument(
        "wallet", nargs="?", choices=("sponsor", "treasury-view", "developer")
    )
    args = parser.parse_args()
    require(bool(args.wallet) == (args.action == "address"), "Пример: address sponsor")
    os.umask(0o077)
    if args.action == "config":
        return config()
    if args.action == "address":
        return address(args.wallet)
    if args.action == "status":
        for name in PORTS:
            try:
                chain = check(name)
                state = "ready" if synced(chain) else "syncing"
                print(
                    name,
                    state,
                    f"{chain['blocks']}/{chain['headers']}",
                    "available",
                    format(rpc(name, "getbalance"), "f"),
                    "pending",
                    format(rpc(name, "getunconfirmedbalance"), "f"),
                    "TAZ",
                )
            except (OSError, httpx.HTTPError, ValueError, SystemExit):
                print(name, "недоступен · проверьте up, сеть, тип кошелька и cookie")
        return
    require(not BASE.is_symlink(), "Используйте обычную папку для тестовых кошельков.")
    endpoint = os.getenv("DOCKER_HOST") or docker(
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}", capture=True
    )
    require(endpoint.startswith("unix://"), "Используйте локальный Docker Desktop.")
    if args.action == "probe":
        probe()
    elif args.action == "init-keychain":
        require(sys.platform == "darwin", "Для этого варианта нужна macOS.")
        with tempfile.TemporaryDirectory(prefix="zb-init-") as work:
            helper = Path(work) / "write-only"
            subprocess.run(
                [
                    "/usr/bin/xcrun",
                    "clang",
                    "-fobjc-arc",
                    "-Wno-deprecated-declarations",
                    "-framework",
                    "Foundation",
                    "-framework",
                    "Security",
                    Path(__file__).with_name("zec_keychain.m"),
                    "-o",
                    helper,
                ],
                check=True,
            )
            initialize(helper)
    elif args.action == "init":
        initialize()
    else:
        running = containers()
        for name in PORTS:
            if args.action == "down":
                if PREFIX + name in running:
                    docker("stop", "-t", "30", PREFIX + name)
            elif PREFIX + name not in running:
                require(exists(name), "Сначала выполните init.")
                zecd(name, "--rpcbind", "0.0.0.0", "--rpcport", "18232", daemon=True)
                print(name, "запускается")


if __name__ == "__main__":
    try:
        main()
    except (OSError, httpx.HTTPError, ValueError, KeyError) as exc:
        sys.exit(
            f"Проверьте Docker, подключение и файлы кошельков ({type(exc).__name__})."
        )
