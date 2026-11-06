#!/bin/sh
set -eu
python manage.py migrate --noinput
python manage.py import_directory
python manage.py add_national_sources
python manage.py import_research
python manage.py import_snapshot
python manage.py reconcile_events
python manage.py import_discovery
python manage.py import_discovery --path data/luma_map_review.json --refresh-existing
python manage.py import_enrichment
python manage.py collectstatic --noinput
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 60 --access-logfile -
