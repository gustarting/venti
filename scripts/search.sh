#!/bin/sh
# Local SearXNG for the existing WSL setup; Compose supplies its own service.
set -eu
cd "$(dirname "$0")/.."
VENTI_ROOT=$(pwd)
VENTI_CACHE="$VENTI_ROOT/.runtime/uv-cache"
if command -v uv >/dev/null 2>&1; then VENTI_UV=uv; else VENTI_UV=/home/gustarting/.local/bin/uv; fi
if [ ! -d .runtime/searxng/.git ]; then
  git clone --no-checkout https://github.com/searxng/searxng.git .runtime/searxng
  git -C .runtime/searxng checkout --detach "$(cat searxng/REVISION)"
fi
# Small reviewed fix for the pinned upstream parser. It is reversible and may
# already be applied; a different upstream layout needs review, not a blind edit.
for VENTI_PATCH in "$VENTI_ROOT"/searxng/patches/*.patch; do
  [ -f "$VENTI_PATCH" ] || continue
  if git -C .runtime/searxng apply --check "$VENTI_PATCH" 2>/dev/null; then
    git -C .runtime/searxng apply "$VENTI_PATCH"
    echo "Corrección del buscador aplicada: $(basename "$VENTI_PATCH")"
  elif ! git -C .runtime/searxng apply --reverse --check "$VENTI_PATCH" 2>/dev/null; then
    echo "La versión de SearXNG no coincide con el parche $VENTI_PATCH. Revisa la instalación."
    exit 1
  fi
done
if [ ! -x .runtime/searxng-venv/bin/python ]; then
  "$VENTI_UV" venv .runtime/searxng-venv --python 3.12 --cache-dir "$VENTI_CACHE"
fi
"$VENTI_UV" pip install --python .runtime/searxng-venv/bin/python -r .runtime/searxng/requirements.txt --cache-dir "$VENTI_CACHE"
.runtime/searxng-venv/bin/python - <<'PY'
from pathlib import Path
import secrets
import shutil
import yaml
path = Path('.runtime/searxng-local.yml')
previous = yaml.safe_load(path.read_text()) if path.exists() else {}
config = yaml.safe_load(Path('searxng/settings.yml').read_text())
config['server'].update(bind_address='127.0.0.1', port=8888,
    secret_key=previous.get('server', {}).get('secret_key') or secrets.token_urlsafe(40))
rendered = yaml.safe_dump(config)
if not path.exists() or path.read_text() != rendered:
    if path.exists():
        shutil.copy2(path, path.with_suffix('.yml.previous'))
    path.write_text(rendered)
    path.chmod(0o600)
    print('Configuración local sincronizada con searxng/settings.yml.')
# Local clients connect directly, so loopback is not a forwarding proxy.
limiter = Path('.runtime/limiter.toml')
shutil.copy2('searxng/limiter.toml', limiter)
PY
if python3 -c "import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:8888/healthz', timeout=2).read().strip() == b'OK'" >/dev/null 2>&1; then
  echo "SearXNG ya está disponible en http://127.0.0.1:8888"
  echo "Si acabas de actualizar la configuración: Ctrl+C en su terminal y vuelve a ejecutar ./scripts/search.sh."
  exit 0
fi
export SEARXNG_SETTINGS_PATH="$VENTI_ROOT/.runtime/searxng-local.yml"
cd "$VENTI_ROOT/.runtime/searxng"
exec "$VENTI_ROOT/.runtime/searxng-venv/bin/python" "$VENTI_ROOT/scripts/searxng_local.py"
