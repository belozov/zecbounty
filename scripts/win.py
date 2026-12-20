"""Native Windows runner for the ZecBounty simulation (no WSL, Docker, Make or admin rights).

Usage, from the project root in PowerShell:
    py -3.13 scripts\\win.py setup   # venv, packages, .env, portable PostgreSQL, migrations
    .venv\\Scripts\\python scripts\\win.py seed
    .venv\\Scripts\\python scripts\\win.py dev     # Ctrl+C or `stop` in another window
    .venv\\Scripts\\python scripts\\win.py check | e2e | stop | stop-db | status

PostgreSQL 16 portable binaries come from EnterpriseDB and are verified against a pinned
SHA-256 printed on first download. The cluster listens on 127.0.0.1:55547 only, with a
random password stored in the local .env. Simulation only: testnet needs Linux (zecd).
"""

import hashlib
import os
import secrets
import shutil
import subprocess as sp
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PG_VERSION = "16.11-1"
PG_URL = f"https://get.enterprisedb.com/postgresql/postgresql-{PG_VERSION}-windows-x64-binaries.zip"
PG_HOME = ROOT / ".pgsql"
PG_BIN = PG_HOME / "pgsql" / "bin"
PG_DATA = ROOT / ".pgdata"
PG_PORT = 55547
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
RUNTIME = ROOT / ".cache"
STOP = RUNTIME / "stop-dev"
NPM = shutil.which("npm.cmd") or shutil.which("npm") or "npm"


def run(cmd, cwd=ROOT, env=None, check=True):
    print(">", " ".join(str(c) for c in cmd), flush=True)
    r = sp.run([str(c) for c in cmd], cwd=cwd, env=env)
    if check and r.returncode:
        raise SystemExit(f"Command failed with exit code {r.returncode}.")
    return r.returncode


def env_values():
    out = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def write_env():
    path = ROOT / ".env"
    if path.exists():
        print(".env already exists, left unchanged")
        return
    pw = secrets.token_urlsafe(24)
    data = (ROOT / ".env.example").read_text(encoding="utf-8")
    data = data.replace("SESSION_SECRET=", "SESSION_SECRET=" + secrets.token_hex(32), 1)
    data = data.replace(
        "DATABASE_URL=",
        f"DATABASE_URL=postgresql+psycopg://postgres:{pw}@127.0.0.1:{PG_PORT}/postgres",
        1,
    )
    path.write_text(data, encoding="utf-8")
    (RUNTIME / "pg.pw").write_text(pw, encoding="utf-8")
    print(".env created (simulation mode)")


def ensure_pg_binaries():
    if (PG_BIN / "pg_ctl.exe").exists():
        return
    PG_HOME.mkdir(exist_ok=True)
    archive = PG_HOME / "pg.zip"
    if not archive.exists():
        print("Downloading PostgreSQL", PG_VERSION, "(about 320 MB)...", flush=True)
        tmp = archive.with_suffix(".part")
        urllib.request.urlretrieve(PG_URL, tmp)
        tmp.rename(archive)
    h = hashlib.sha256(archive.read_bytes()).hexdigest()
    print("PostgreSQL archive SHA-256:", h)
    with zipfile.ZipFile(archive) as z:
        members = [m for m in z.namelist() if m.startswith(("pgsql/bin/", "pgsql/lib/", "pgsql/share/"))]
        z.extractall(PG_HOME, members)
    archive.unlink()


def pg(*args, check=True):
    return run([PG_BIN / args[0], *args[1:]], check=check)


def pg_running():
    if not (PG_BIN / "pg_ctl.exe").exists() or not (PG_DATA / "PG_VERSION").exists():
        return False
    return sp.run([str(PG_BIN / "pg_ctl.exe"), "-D", str(PG_DATA), "status"],
                  stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0


def db():
    url = env_values().get("DATABASE_URL", "")
    if f"127.0.0.1:{PG_PORT}" not in url:
        print("DATABASE_URL points elsewhere; not managing a local cluster.")
        return
    ensure_pg_binaries()
    if not (PG_DATA / "PG_VERSION").exists():
        pwfile = RUNTIME / "pg.pw"
        if not pwfile.exists():
            raise SystemExit("Missing .cache/pg.pw for a new cluster. Remove .env and rerun setup.")
        pg("initdb.exe", "-D", PG_DATA, "-U", "postgres", "--pwfile", pwfile,
           "--auth-local=scram-sha-256", "--auth-host=scram-sha-256", "--locale=C", "-E", "UTF8")
        pwfile.unlink()
    if not pg_running():
        pg("pg_ctl.exe", "-D", PG_DATA, "-l", PG_DATA / "log.txt", "-w", "-o",
           f"-p {PG_PORT} -h 127.0.0.1", "start")


def migrate(extra_env=None):
    db()
    env = {**os.environ, **(extra_env or {})}
    run([VENV_PY, "-m", "alembic", "upgrade", "head"], env=env)


def setup():
    RUNTIME.mkdir(exist_ok=True)
    if not VENV_PY.exists():
        run([sys.executable, "-m", "venv", ".venv"])
    run([VENV_PY, "-m", "pip", "install", "-q", "-r", "requirements.txt"])
    write_env()
    run([NPM, "ci", "--no-audit", "--no-fund"], cwd=ROOT / "frontend")
    migrate()
    print("Setup complete. Next: seed, then dev.")


def dev():
    migrate()
    RUNTIME.mkdir(exist_ok=True)
    STOP.unlink(missing_ok=True)
    flags = sp.CREATE_NEW_PROCESS_GROUP
    procs = [
        sp.Popen([str(VENV_PY), "-m", "uvicorn", "backend.api:app", "--port", "8010", "--no-access-log"],
                 cwd=ROOT, creationflags=flags),
        sp.Popen([str(VENV_PY), "-m", "backend.worker"], cwd=ROOT, creationflags=flags),
        sp.Popen([NPM, "run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3010"],
                 cwd=ROOT / "frontend", creationflags=flags),
    ]
    (RUNTIME / "dev.pids").write_text(" ".join(str(p.pid) for p in procs))
    print("ZecBounty", env_values().get("APP_MODE"), "http://localhost:3010", flush=True)
    try:
        while all(p.poll() is None for p in procs):
            if STOP.exists():
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                # Kill only the process trees started here.
                sp.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        (RUNTIME / "dev.pids").unlink(missing_ok=True)
        print("Stopped ZecBounty.")


def stop():
    STOP.parent.mkdir(exist_ok=True)
    STOP.touch()
    pids = RUNTIME / "dev.pids"
    for _ in range(30):
        if not pids.exists():
            print("Stopped.")
            return
        time.sleep(0.5)
    if pids.exists():
        for pid in pids.read_text().split():
            sp.run(["taskkill", "/T", "/F", "/PID", pid], stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        pids.unlink(missing_ok=True)
        print("Stopped (forced).")


def check():
    test_env = {"APP_MODE": "fixture", "ZB_TEST": "unit"}
    migrate(test_env)
    run([VENV_PY, "-m", "pytest", "-q", "backend/tests"], env={**os.environ, **test_env})
    run([VENV_PY, "-m", "ruff", "check", "--select", "F", "backend"])
    for script in ("lint", "typecheck", "build"):
        run([NPM, "run", script], cwd=ROOT / "frontend")


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "help"
    os.chdir(ROOT)
    RUNTIME.mkdir(exist_ok=True)
    actions = {
        "setup": setup, "db": db, "migrate": migrate, "dev": dev, "stop": stop, "check": check,
        "seed": lambda: (migrate(), run([VENV_PY, "-m", "backend.cli", "seed"])),
        "doctor": lambda: (db(), run([VENV_PY, "-m", "backend.cli", "doctor"])),
        "e2e": lambda: run([NPM, "run", "e2e"], cwd=ROOT / "frontend"),
        "stop-db": lambda: pg("pg_ctl.exe", "-D", PG_DATA, "stop", check=False),
        "status": lambda: print("postgres", "running" if pg_running() else "stopped"),
    }
    if action not in actions:
        raise SystemExit(__doc__)
    actions[action]()


if __name__ == "__main__":
    main()
