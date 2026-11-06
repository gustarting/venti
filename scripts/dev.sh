#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if ! command -v uv >/dev/null 2>&1; then
  if [ -x /home/gustarting/.local/bin/uv ]; then VENTI_UV=/home/gustarting/.local/bin/uv; else echo "Instala uv: https://docs.astral.sh/uv/"; exit 1; fi
else VENTI_UV=uv; fi
"$VENTI_UV" sync --frozen --extra ocr
if [ ! -f .env ]; then echo "Copia .env.example a .env y configura DATABASE_URL y DJANGO_SECRET_KEY."; exit 1; fi
if [ -d .runtime/pgdata ] && [ -x .runtime/postgres/usr/lib/postgresql/16/bin/pg_ctl ]; then
  VENTI_ROOT=$(pwd)
  export LD_LIBRARY_PATH="$VENTI_ROOT/.runtime/postgres/usr/lib/x86_64-linux-gnu"
  if ! .runtime/postgres/usr/lib/postgresql/16/bin/pg_ctl -D .runtime/pgdata status >/dev/null 2>&1; then
    .runtime/postgres/usr/lib/postgresql/16/bin/pg_ctl -D .runtime/pgdata -l .runtime/postgres.log -o "-p 55432 -h 127.0.0.1 -k $VENTI_ROOT/.runtime" start
  fi
fi
.venv/bin/python manage.py migrate
.venv/bin/python manage.py import_directory
.venv/bin/python manage.py add_national_sources
.venv/bin/python manage.py import_research
.venv/bin/python manage.py import_snapshot
.venv/bin/python manage.py reconcile_events
.venv/bin/python manage.py import_discovery
.venv/bin/python manage.py import_discovery --path data/luma_map_review.json --refresh-existing
.venv/bin/python manage.py import_enrichment
exec .venv/bin/python manage.py runserver 0.0.0.0:8000
