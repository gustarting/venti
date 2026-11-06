#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export LD_LIBRARY_PATH="$(pwd)/.runtime/postgres/usr/lib/x86_64-linux-gnu"
exec .runtime/postgres/usr/lib/postgresql/16/bin/pg_ctl -D .runtime/pgdata stop -m fast
