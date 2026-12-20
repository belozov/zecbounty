"""Local supervisor. Stop only the processes we created."""

import fcntl, os, signal, subprocess as sp, sys, time
from pathlib import Path
from dotenv import dotenv_values

root = Path(__file__).resolve().parents[1]
mode = os.getenv("APP_MODE") or dotenv_values(root / ".env").get("APP_MODE")
origin = os.getenv("APP_ORIGIN") or dotenv_values(root / ".env").get("APP_ORIGIN")
processes = []
runtime = root / ".cache"
runtime.mkdir(exist_ok=True)
lock = (runtime / "dev.lock").open("a")
stop = runtime / "stop-dev"
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    if "--stop" not in sys.argv:
        raise SystemExit("ZecBounty is already running. Use make stop first.")
    stop.touch()
    fcntl.flock(lock, fcntl.LOCK_EX)
    print("Stopped ZecBounty.")
    raise SystemExit(0)
if "--stop" in sys.argv:
    raise SystemExit(0)
stop.unlink(missing_ok=True)


def end(*_):
    raise SystemExit()


signal.signal(signal.SIGTERM, end)
signal.signal(signal.SIGINT, end)
try:
    print("ZecBounty", mode, origin, flush=True)
    for cwd, args in [
        (
            root,
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.api:app",
                "--port",
                "8010",
                "--no-access-log",
            ],
        ),
        (root, [sys.executable, "-m", "backend.worker"]),
        (
            root / "frontend",
            ["npm", "run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3010"],
        ),
    ]:
        processes.append(sp.Popen(args, cwd=cwd, start_new_session=True))
    while all(p.poll() is None for p in processes):
        if stop.exists():
            raise SystemExit(0)
        time.sleep(0.5)
    raise SystemExit("Service stopped. Check ports 3010 and 8010.")
finally:
    for p in processes:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
    for p in processes:
        p.wait(timeout=15)
