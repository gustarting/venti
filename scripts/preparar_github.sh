#!/bin/sh
# Refresh the approved snapshot and preview without sending anything to GitHub.
set -eu
cd "$(dirname "$0")/.."
./scripts/preparar_publicacion.sh "$@"
echo "Datos públicos listos en data/public_events.json."
echo "Revisa tus cambios, crea el commit y ejecuta git push cuando quieras subirlos."
