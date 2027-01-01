# Venti: arquitectura, ejecución, tests y publicación

## 1. Arquitectura en una imagen

```
TU PC (WSL) — privado                               GITHUB                       CLOUDFLARE PAGES — público
──────────────────────────────────                  ─────────────────────        ─────────────────────────
SearXNG (:8888) ─┐                                  Actions (publicar.yml):      Sitio estático (HTML/CSS/JS)
Scrapling/OCR ───┼─► crawler/ingestion ─► Postgres  1. verificar_github.py       Sin Django, sin BD.
Fuentes web ─────┘   (refresh_events)     (:55432)  2. test_public_snapshot      Funciona con tu PC apagado.
                                            │       3. Postgres temporal
                                            ▼       4. build_public_site
                          export_public_snapshot    5. dist.zip ──────────────►  wrangler pages deploy
                                            │
                                            ▼
                         data/public_events.json ── git push ──►
```

Idea clave: **la base de datos nunca sale de tu PC**. Lo único que viaja es un snapshot JSON con los
eventos aprobados (`is_published=True` y no duplicados). GitHub lo vuelve a cargar en un Postgres
desechable, renderiza las plantillas Django a HTML estático y lo sube a Cloudflare.

### Piezas del código

| Carpeta | Qué hace |
|---|---|
| `config/settings.py` | Todo por variables de entorno (`.env`). Solo acepta PostgreSQL. Flags: `PUBLIC_ACCOUNTS_ENABLED`, `PRESENCE_ENABLED`, `DISCOVERY_BROWSER_ENABLED`, `DISCOVERY_OCR_ENABLED`. |
| `events/models.py` | `Event`, `Community`, `Source`, `Evidence`, `Topic`, `DiscoveredLink`, `CrawlRun`… |
| `events/services/search.py`, `discovery.py` | Busca enlaces nuevos en SearXNG. |
| `events/services/crawler.py` + `extractors.py`, `platforms.py` | Visita fuentes conocidas con adaptadores por sitio (Luma, Peruanos.dev, GDG, JSON-LD…). |
| `events/services/progressive.py` | Extracción escalonada: HTML → navegador → OCR → LLM opcional. |
| `events/services/ingestion.py` | Normaliza y deduplica → crea/actualiza `Event` + `Evidence`. |
| `events/services/http.py` | Descargas seguras (allowlist de hosts, bloquea IPs privadas). |
| `events/services/public_snapshot.py` | Exporta/restaura el JSON público. |
| `events/services/static_site.py` | Renderiza las vistas Django a archivos en `dist/` + `dist.zip`. |
| `events/management/commands/` | Todas las operaciones (importar, rastrear, exportar). |
| `templates/`, `static/` | Frontend. En la web estática, filtros y "Mi agenda" funcionan con JS (`catalogue.js`, `saved.js` → localStorage). |
| `private/comunidades.{html,md}` | Directorio privado de comunidades. Nunca se publica. |

Celery/Redis/Docker Compose existen para automatizar el rastreo cada 48 h, pero **el flujo real es manual en WSL**; no son necesarios.

---

## 2. Ejecutar en local

```bash
cd ~/venti/peru_eventos
./scripts/dev.sh
```

Hace: `uv sync` → arranca Postgres local (`.runtime/`, puerto 55432) → `migrate` → importaciones idempotentes → `runserver` en http://localhost:8000.
Deja esa terminal abierta. Ctrl+C detiene Django (Postgres sigue; `./scripts/stop-local-db.sh` lo para).

Requisito: existe `.env` (copia de `.env.example`).

Nota: `/admin/` devuelve 404 a propósito porque `PUBLIC_ACCOUNTS_ENABLED=0` (ver `events/middleware.py`).
Para usar el admin en local: pon `PUBLIC_ACCOUNTS_ENABLED=1` en `.env`, reinicia y ejecuta `uv run python manage.py createsuperuser`.
Esto no afecta la web pública (el build de GitHub fuerza `0`).

---

## 3. Tests

Necesitan el Postgres local encendido (lo arranca `dev.sh`; Django crea una BD de test temporal).

```bash
uv run python manage.py test events                                   # todos
uv run python manage.py test events.test_public_snapshot              # un archivo
uv run python manage.py test events.tests.NombreClase.test_metodo     # un test
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run ruff check .
```

Archivos de test: `events/tests.py` y `events/test_*.py`. GitHub solo corre `events.test_public_snapshot`.

---

## 4. Guía: actualizar eventos y publicar (paso a paso)

### Paso 0 — Abrir terminales

- **Terminal 1:** `cd ~/venti/peru_eventos && ./scripts/dev.sh` (Postgres + Django). Obligatoria.
- **Terminal 2:** `cd ~/venti/peru_eventos && ./scripts/search.sh` (SearXNG). Solo si quieres buscar fuentes nuevas.

### Paso 1 — Buscar y actualizar eventos (Terminal 3)

```bash
cd ~/venti/peru_eventos
./scripts/preparar_github.sh --actualizar
```

Esto ejecuta, en orden:

1. `refresh_events` → rastrea fuentes conocidas + busca en SearXNG → guarda en tu Postgres.
2. `export_public_snapshot` → escribe `data/public_events.json` (solo eventos publicados).
3. `export_site` → genera `dist/` y `dist.zip` (vista previa local) + `private/comunidades.*`.

`--actualizar` también busca convocatorias en hack0.dev (`import_hack0 --apply`). Antes de aceptar una, el importador abre el enlace publicado por el organizador y comprueba allí el título, la fecha, la comunidad y la temática. Las fichas sin confirmación quedan pendientes en el informe.
Para ver primero qué entraría, sin guardar nada:

```bash
.venv/bin/python manage.py import_hack0            # muestra la revisión y los motivos
.venv/bin/python manage.py import_hack0 --apply    # guarda eventos y fuentes oficiales
```

También ejecuta `verify_modes --apply`: abre la página de Luma de cada próximo evento y lee si es presencial o virtual (Google Meet, Zoom, YouTube…) y su ciudad, porque hack0 suele marcar como «presencial» eventos que son virtuales. Para ver los cambios sin aplicarlos: `.venv/bin/python manage.py verify_modes`.

Antes de exportar, el script ejecuta `merge_duplicates --apply`: si dos eventos tienen el mismo enlace, o la misma ciudad, hora y un título parecido, conserva solo el anuncio más completo y el otro redirige a él (no se borra nada). Para ver qué fusionaría sin aplicar: `.venv/bin/python manage.py merge_duplicates`.

Sin SearXNG:

```bash
.venv/bin/python manage.py refresh_events --searches 0
./scripts/preparar_github.sh
```

Si solo editaste la BD a mano (sin rastrear): `./scripts/preparar_github.sh` (sin `--actualizar`).

### Paso 2 — Revisar antes de subir

```bash
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist   # abre http://localhost:8080, Ctrl+C al terminar
git status
git diff --stat
```

Debes ver cambios en `data/public_events.json` (y quizá `static/event-images/`). Si no cambió nada, no hay nada que publicar.

### Paso 3 — Commit

```bash
git add data/public_events.json data/public_site.json data/event_image_assets.json static/event-images/
python3 scripts/verificar_github.py              # comprueba rutas y datos preparados
bash scripts/verificar_secretos.sh               # revisa el historial y el índice
git diff --cached --stat                          # revisa exactamente qué va en el commit
git commit -m "chore(data): update published events"
```

Nunca `git add .` ni `git add -A`: podrías arrastrar archivos que no deben subir.

### Paso 4 — Push (esto publica)

```bash
git push
```

GitHub Actions corre automáticamente en cada push a `main`:

1. **Verificar y generar la web** (tests + build).
2. **Actualizar Cloudflare Pages** (deploy).

### Paso 5 — Confirmar el deploy

```bash
gh run list --workflow publicar.yml --limit 5
gh run watch                    # sigue la ejecución en vivo
```

Ambas tareas en verde → abre tu URL `*.pages.dev` y recarga con Ctrl+Shift+R (caché hasta 1 h).
Si algo falla, la web anterior sigue en línea; abre la ejecución y busca el primer paso rojo.

### Variante — solo cambios de diseño (templates/CSS/JS)

No hace falta rastrear ni exportar:

```bash
git add templates/... static/app.css
python3 scripts/verificar_github.py
bash scripts/verificar_secretos.sh
git commit -m "feat(ui): ..."
git push
```

---

## 5. Errores frecuentes

| Síntoma | Causa |
|---|---|
| La web muestra eventos viejos | Cambiaste la BD pero no corriste `preparar_github.sh` o no hiciste commit de `data/public_events.json`. |
| "Actualizar Cloudflare Pages" aparece omitido | Falta la variable `CLOUDFLARE_PAGES_PROJECT` en GitHub, o el push no fue a `main`. |
| Error de autorización en Cloudflare | Revisa secretos `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID`. |
| Tests fallan con error de conexión | Postgres local apagado: corre `./scripts/dev.sh`. |
| Un evento nuevo no aparece | Quedó con `is_published=False` (p. ej. filtrado como no técnico) o como duplicado. |
