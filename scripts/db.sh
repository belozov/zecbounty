#!/bin/sh
set -eu
# Only operate on the cluster created specifically for this working directory.
case "${DATABASE_URL:-}" in
  "") grep -Fq "host=$PWD/.pgdata&port=55547" .env || exit 0 ;;
  *) exit 0 ;;
esac
test -f .pgdata/PG_VERSION || initdb -D .pgdata --auth-local=trust --auth-host=reject --locale=C -E UTF8
if ! pg_ctl -D .pgdata status >/dev/null 2>&1; then
    pg_ctl -D .pgdata -l .pgdata/log -o "-k '$PWD/.pgdata' -p 55547 -h ''" start
fi
