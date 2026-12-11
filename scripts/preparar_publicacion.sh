#!/bin/sh
# Keep discovery local; publish only the explicit static export.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
  "") ;;
  --actualizar)
    .venv/bin/python manage.py refresh_events
    # hack0 is an extra source: if it is unreachable, still publish what we have.
    .venv/bin/python manage.py import_hack0 --apply \
      || echo "Aviso: no se pudo importar hack0; se continúa sin sus eventos nuevos."
    # Luma's own page says if each event is in person or remote (and its city).
    .venv/bin/python manage.py verify_modes --apply \
      || echo "Aviso: no se pudo verificar la modalidad en Luma; se conserva lo guardado." ;;
  *) echo "Uso: ./scripts/preparar_publicacion.sh [--actualizar]"; exit 2 ;;
esac
# Same event announced twice (same link, or same city/time and similar title): keep one.
.venv/bin/python manage.py merge_duplicates --apply
.venv/bin/python manage.py export_public_snapshot
.venv/bin/python manage.py export_site
echo "Paquete listo: dist.zip. Sube ese ZIP a tu proyecto existente de Cloudflare Pages."
