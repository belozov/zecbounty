#!/usr/bin/env bash
set -euo pipefail
cd /app
export APP_MODE=fixture
: "${DATABASE_URL:?Set a dedicated PostgreSQL connection string}"
: "${SESSION_SECRET:?Set a dedicated random session secret}"
export APP_ORIGIN="${APP_ORIGIN:-${RENDER_EXTERNAL_URL:-}}"
[[ "$APP_ORIGIN" == https://* ]] || { echo "Set APP_ORIGIN to the public HTTPS origin."; exit 1; }
case "$DATABASE_URL" in
  postgres://*) export DATABASE_URL="postgresql+psycopg://${DATABASE_URL#postgres://}" ;;
  postgresql://*) export DATABASE_URL="postgresql+psycopg://${DATABASE_URL#postgresql://}" ;;
  postgresql+psycopg://*) ;;
  *) echo "Expected a PostgreSQL connection string."; exit 1 ;;
esac
alembic upgrade head
python -m backend.cli seed
pids=()
stop() {
  trap - EXIT TERM INT
  if (( ${#pids[@]} )); then
    kill "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" 2>/dev/null || true
  fi
}
trap stop EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
uvicorn backend.api:app --host 127.0.0.1 --port 8010 --no-access-log &
pids+=("$!")
python -m backend.worker &
pids+=("$!")
(cd /web && exec node node_modules/next/dist/bin/next start --hostname 0.0.0.0 --port "${PORT:-10000}") &
pids+=("$!")
set +e
wait -n "${pids[@]}"
status=$?
(( status != 0 )) || status=1
exit "$status"
