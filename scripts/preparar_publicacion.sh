#!/bin/sh
# Keep discovery local; publish only the explicit static export.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
  "") ;;
  --actualizar) .venv/bin/python manage.py refresh_events ;;
  *) echo "Uso: ./scripts/preparar_publicacion.sh [--actualizar]"; exit 2 ;;
esac
.venv/bin/python manage.py export_public_snapshot
.venv/bin/python manage.py export_site
echo "Paquete listo: dist.zip. Sube ese ZIP a tu proyecto existente de Cloudflare Pages."
