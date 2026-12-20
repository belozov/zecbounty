import os
import secrets
from pathlib import Path

base = Path(__file__).resolve().parents[1]
env = base / ".env"
if not env.exists():
    data = (base / ".env.example").read_text()
    data = data.replace("SESSION_SECRET=", "SESSION_SECRET=" + secrets.token_hex(32))
    url = f"postgresql+psycopg:///postgres?host={base}/.pgdata&port=55547"
    data = data.replace("DATABASE_URL=", "DATABASE_URL=" + url)
    with os.fdopen(os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
        f.write(data)
