# Venti · Radar tecnológico del Perú

Agenda de eventos tecnológicos del Perú construida con **Django 5.2 LTS y PostgreSQL**. Consulta la [web en Cloudflare Pages](https://conectame.pages.dev/).

El repositorio incluye el código, los eventos aprobados y las miniaturas públicas. Para probar una copia nueva, sigue la [guía de generación desde el catálogo público](docs/GITHUB_PRIVADO_Y_PUBLICACION.md). La base editorial, las credenciales y los archivos de investigación se conservan fuera de Git.

Antes de enviar cambios, revisa la [política de seguridad](SECURITY.md). Para avisar de una posible filtración usa el canal privado que se indica allí.

## Abrir una instalación editorial ya preparada en WSL

La vista previa usa **http://localhost:8000**. PostgreSQL local escucha únicamente en `127.0.0.1:55432`. Los datos y binarios locales están en `.runtime/`, excluidos de Git y Docker.

Para volver a arrancar desde esta copia:

```bash
cd ~/venti/peru_eventos
./scripts/dev.sh
```

La guía con los pasos y la explicación de cada comando está en [docs/GUIA_EJECUCION.md](docs/GUIA_EJECUCION.md).

La versión pública actual se prepara para **Cloudflare Pages**: agenda con filtros y guardados en el navegador, sin login, directorio público ni contador. La investigación queda local y el directorio se actualiza como HTML/Markdown privado. Consulta la [guía de publicación y analítica privada](docs/PUBLICACION_CLOUDFLARE_Y_ANALYTICS.md) y la [guía rápida por terminal](docs/GUIA_RAPIDA.md). Google Analytics 4 queda preparado y solo se activa al introducir el ID real del propietario.

## Publicación desde GitHub

Desde la instalación editorial, ejecuta `./scripts/preparar_github.sh` para regenerar el archivo aprobado `data/public_events.json` y la vista previa. El flujo [Preparar y publicar Venti](.github/workflows/publicar.yml) comprueba el historial y el catálogo, ejecuta las pruebas y reconstruye el sitio. La publicación en Cloudflare queda limitada a `main` del repositorio original. Las propuestas de cambios solo se verifican.

GitHub usa PostgreSQL temporal y los paquetes de `requirements-public.txt`. Para editar el frontend basta con cambiar el código y enviar los cambios. Para publicar cambios de eventos, regenera primero el catálogo aprobado.

Una copia nueva del repositorio reconstruye la agenda pública; las instrucciones antiguas de importación/investigación que aparecen más abajo requieren los archivos editoriales locales excluidos de Git. Conserva tu base editorial en tu equipo.

La [corrección del descubrimiento](docs/CORRECCION_DESCUBRIMIENTO.md) documenta la selección de candidatos, las pausas de SearXNG y la validación progresiva. Usa `manage.py refresh_events` para actualizar agendas y descubrir convocatorias en una sola ejecución.

La [corrección del 6 de noviembre](docs/CORRECCION_DESCUBRIMIENTO_2026-11-06.md) añade continuidad entre pausas normales, reparación reproducible de DuckDuckGo y extracción de grupos presenciales de WE Educación con sus evidencias de fecha y precio.

El script sincroniza el entorno bloqueado, inicia el PostgreSQL aislado cuando existe y aplica migraciones/importaciones idempotentes. Si el puerto 8000 ya está ocupado por esta vista previa, abre el servidor existente o detén ese proceso antes de arrancar otra copia.

## Frontend renovado

La interfaz conserva Django y renderizado en servidor. Usa una paleta oscura carbón/salvia, búsqueda sin tildes y por varias palabras (incluidos comunidad, tema y ciudad), filtros activos removibles, accesos rápidos y filtros secundarios desplegables. La búsqueda GET local funciona sin JavaScript; filtros y guardados de la exportación estática usan JavaScript. Las decisiones visuales están en [DESIGN.md](DESIGN.md).

Las imágenes son opcionales: se extraen de metadatos publicados del evento y pueden corregirse en el administrador. La migración `0005` añade `Event.image_url`. El snapshot de imágenes preserva la fuente y la fecha del evento; no cambia su verificación.

```bash
uv run python manage.py enrich_event_images --cached-dir .runtime/expanded-research --online --limit 80 --export data/event_images.json
uv run python manage.py cache_event_images --limit 100
uv run python manage.py collectstatic --noinput
```

Estos comandos son preparación fuera de las solicitudes de visitantes. `cache_event_images` genera WebP locales a dos tamaños sin ampliar los originales, con Pillow. Las imágenes de Luma se solicitan a su CDN en tamaños menores; otras fuentes que impiden descargar sus imágenes conservan la URL HTTPS original; la tarjeta recupera la fecha y tipo si falla. Para publicar las miniaturas, incluye `static/event-images/` y `data/event_image_assets.json`. `data/event_images.json` queda en el entorno editorial. Para nuevas imágenes extraídas en rastreos, vuelve a ejecutar la preparación de miniaturas y `collectstatic` antes de desplegar. No se añadieron tareas periódicas nuevas.

Impeccable está instalado para este proyecto en `.agents/skills/impeccable`. El lanzador se ejecuta con `.agents/skills/impeccable/scripts/impeccable` (o con `sh` si pierde el permiso de ejecución al copiarlo). No se activaron hooks automáticos; se ejecutó el detector manual y se complementó con verificación real en navegador. Consulta [docs/FRONTEND.md](docs/FRONTEND.md) para resultados y límites.

## Funcionalidades

- La agenda abre en **Lima y todas las modalidades**. Callao se agrupa en Lima, conserva su ubicación publicada y sigue siendo un término de búsqueda. «Todo el Perú» muestra la agenda nacional; también se incluyen los eventos virtuales sin ciudad específica al elegir Lima.
- **Todos los eventos futuros**, desde hoy y sin límite superior de fecha. Hora local America/Lima; se conserva el archivo de actividades pasadas.
- Eventos ordenados por fecha, agrupados por **mes, semana o día**, mostrando todos los resultados sin paginación.
- Tarjetas compactas, tres por fila en escritorio y con imágenes del mismo tamaño. La imagen, el título y «Ver evento» abren la inscripción del organizador; el marcador guarda en este navegador y la fecha abre la ficha interna. La evidencia de consulta se conserva en la ficha, sin ocupar espacio en la tarjeta.
- Los **24 temas en inglés** (incluye Hardware, Networking e IT), seleccionables en conjunto; coincidencia OR entre temas.
- Búsqueda por evento/organizador, filtros por ciudad, modalidad, precio, moneda, tipo de actividad y periodo. Cusco y Cuzco se tratan como la misma ciudad.
- Detalles con enlaces de convocatoria, precio, hora, requisitos, estado, evidencias y última consulta.
- Se conservan fechas tentativas y datos desconocidos; no se inventan cupos ni plazos.
- Descarga `.ics` con UTC cuando se conoce la hora y evento de día completo cuando falta.
- Mi agenda sin cuenta: guardados locales en cada navegador. Las funciones anteriores de cuentas y correo quedan suspendidas y sus datos se conservan.
- El mecanismo anterior de recordatorios se conserva suspendido, con sus datos e historial.
- Eventos cancelados/reprogramados sin nueva fecha y actividades claramente no técnicas se excluyen del listado.
- Directorio privado de comunidades/fuentes con evidencia y resultados de rastreo; se exporta fuera de la carpeta pública.
- La administración web queda suspendida en el modo público; la gestión y la investigación permanecen locales.

## Instalación editorial en otra máquina con los archivos de investigación

Necesitas Python 3.12+, uv y PostgreSQL 14+. Docker Compose incluye PostgreSQL 16 y Redis.

```bash
cp .env.example .env
# Sustituye los valores de ejemplo y configura los hosts antes de iniciar el servidor.
uv sync --frozen --extra ocr
uv run python manage.py migrate
uv run python manage.py import_directory
uv run python manage.py add_national_sources
uv run python manage.py import_research
uv run python manage.py import_snapshot
uv run python manage.py reconcile_events
uv run python manage.py import_discovery
uv run python manage.py import_discovery --path data/luma_map_review.json --refresh-existing
uv run python manage.py import_enrichment
uv run python manage.py runserver
```

`uv.lock` fija las versiones. No publiques `.env`, `.runtime/` o la base de datos. La clave y contraseña de esta copia local se generaron aleatoriamente y permanecen en archivos ignorados.

## Docker Compose y búsqueda cada 48 horas

```bash
docker compose up --build -d
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py crawl_sources --workers 3 --pages 4
```

Compose separa seis servicios: web/Gunicorn, PostgreSQL, Redis, SearXNG, trabajador Celery y **un único** Celery Beat. La web carga el snapshot de investigación incluido antes de recibir tráfico.

- Beat despacha consultas cada 172800 segundos (**48 horas**).
- Solo despacha fuentes pendientes o cuya última tentativa supera 48 horas. El comando de rastreo tampoco limita la cantidad total de fuentes salvo que se indique `--limit`.
- Cada fuente tiene una concesión temporal en PostgreSQL para evitar rastreos solapados.
- Los límites de frecuencia por dominio se reservan en PostgreSQL, también entre trabajadores.
- Beat revisa los recordatorios cada 60 segundos; no espera al próximo rastreo.
- El worker procesa tareas independientes. La solicitud HTTP de un visitante nunca rastrea internet. SearXNG descubre enlaces nuevos con consultas bilingües y rotación por comunidad, tema y ciudad; el worker valida las páginas originales antes de crear eventos.

Para lanzar inmediatamente el trabajo en una instalación con Redis:

```bash
uv run celery -A config.celery call events.tasks.dispatch_crawls
```

La imagen Compose es una preparación de despliegue; esta sesión comprobó la app directamente en WSL, no ejecutó Docker. La vista previa local no implica que Celery/Redis estén ejecutándose. Con Compose, worker y beat deben permanecer activos para la automatización continua.

## Investigación real y datos iniciales

La ampliación del **04/11/2026** integra **SearXNG + Scrapling + PaddleOCR + PostgreSQL**, manteniendo las plantillas, estilos, JavaScript y vistas existentes. `data/discovery_research.json` contiene 17 convocatorias nuevas revisadas, 29 perfiles de comunidad enriquecidos y sus fuentes y relaciones. Las páginas ambiguas quedan pendientes; no se trasladan fechas antiguas al futuro.

```bash
# En una terminal: buscador local (en Compose ya existe el servicio searxng).
./scripts/search.sh
# En otra terminal, desde peru_eventos:
.venv/bin/python manage.py import_enrichment
.venv/bin/python manage.py refresh_events
.venv/bin/python manage.py crawl_sources --workers 3 --pages 4
```

La guía de extracción, los resultados reales y las limitaciones están en [DESCUBRIMIENTO.md](docs/DESCUBRIMIENTO.md). La instalación completa usa `uv sync --frozen --extra ocr` y `PLAYWRIGHT_BROWSERS_PATH="$PWD/.runtime/browsers" .venv/bin/playwright install chromium`. El LLM local es opcional y sus interpretaciones quedan pendientes de revisión.

La revisión posterior del mapa tecnológico de Luma está en `data/luma_map_review.json`: **18 convocatorias verificadas, dos nuevas y 16 actualizadas**, conservando IDs y guardados. Incluye listas de espera, cupos agotados, requisitos, imágenes y resúmenes. La actualización explícita usa `--refresh-existing`; solo aplica evidencias más recientes que la verificación del registro. Consulta [Luma y tarjetas compactas](docs/LUMA_Y_TARJETAS.md).

La ampliación del **25/10/2026** está en `data/platform_research.json`: 70 convocatorias revisadas y 225 fuentes documentadas. La carga local añadió 51 eventos y conservó los 126 registros anteriores, salvo la agrupación solicitada de Callao en Lima. `import_discovery` añade eventos y evidencias sin sobrescribir los campos de eventos ya existentes; repetirlo no genera duplicados. Las discrepancias quedan en «Convocatorias por confirmar». Consulta el [informe y ejemplo de uso](docs/INVESTIGACION_PLATAFORMAS_2026-10-25.md).

`data/legacy_directory.json` es una copia del conjunto original de 150 referencias y 32 eventos. El importador conserva esos datos como históricos, sin cambiar su fecha por una consulta de hoy. Las fechas solo por año no se publican como un día inventado.

`data/research_snapshot.json` conserva los eventos extraídos en esta implementación, sus fuentes y la fecha real de consulta. No mueve las fechas para llenar el calendario: cuando su fecha de inicio queda en el pasado, dejan de aparecer en la agenda futura. La importación del snapshot tampoco simula un nuevo rastreo.

`data/national_research.json` conserva la ampliación nacional: fuentes, convocatorias, consultas de búsqueda realizadas, señales de fecha/precio y ofertas pendientes. `import_research` conserva la fecha de esa consulta; restaurarlo no simula una verificación nueva. Se revisaron las 14 ciudades solicitadas, fuentes universitarias, LinkedIn, Facebook y promotores con TikTok. Los bloqueos o resultados no fechados quedan documentados.

El directorio local `private/comunidades.html` conserva fuentes y **convocatorias por confirmar**; `/comunidades/` ya no es una ruta pública. Incluye cursos de pago con precios PEN, concursos de robótica, hackatones universitarias y semanas tecnológicas. No se adivina el año ni se convierte USD a soles. Las tarifas de espectador y competidor se distinguen en los concursos. Las fuentes secundarias se identifican en las notas.

`reconcile_events` relaciona anuncios duplicados sin borrar IDs ni datos privados. Sus enlaces de detalle anteriores redirigen a la ficha canónica. La prioridad de rastreo es editorial, no un ranking de calidad.

El alcance por ciudad, las fuentes y los límites están en [docs/INVESTIGACION_NACIONAL.md](docs/INVESTIGACION_NACIONAL.md). El CSV público actualizado está en `data/upcoming_events.csv`.

```bash
uv run python manage.py crawl_sources --workers 3 --pages 4
# Una fuente concreta:
uv run python manage.py crawl_sources --source 1 --limit 1 --workers 1 --pages 4
```

Adapters implementados:

- **Peruanos.dev**: API pública de eventos con fechas explícitas, organizadores, imágenes y enlaces.
- **Eventos En Lima**: calendario público Next.js con conversión de UTC a America/Lima y selección de actividades técnicas. Estos dos directorios aportan nuevos registros y evidencias; sus actualizaciones no sobrescriben campos de eventos existentes.
- **JSON-LD Event**: nombre, fechas ISO, dirección, ofertas, disponibilidad y patrocinadores publicados.
- **Crafter / Next.js Flight**: calendario público serializado con fechas y enlaces de eventos.
- **Bevy / GDG**: datos públicos de capítulos y eventos en el HTML de Next.js.
- **Takernal**: fecha explícita del encuentro Choco Devs, conservada como tentativa.
- **Perú Tech Week**: agenda HTML embebida, con año y encabezados de día explícitos.
- **Convocatorias curadas**: revalida títulos y fechas explícitas, y comprueba el precio publicado en PEN; si cambian, exige nueva revisión.
- Seguimiento acotado de enlaces de eventos del mismo host, con presupuesto de páginas.

Las páginas sin datos estructurados, contenido detrás de login, cambios de HTML, robots o errores quedan registradas como pendientes, limitadas o sin extracción. `Sin fechas extraíbles` no significa que la comunidad esté inactiva. No se eluden CAPTCHAs ni bloqueos, y no se inicia sesión en comunidades externas.

Las relaciones de patrocinio de una página de conferencia se conservan en `CommunityPartner`, con fuente y consulta. No se asignan automáticamente a otro evento ni a una próxima edición. `Sponsor` se usa para relaciones explícitas del evento en datos estructurados.

## Recordatorios por correo (suspendidos en la web pública)

La copia local usa **console.EmailBackend**: los correos aparecen en consola, no se envían a personas reales. Configura SMTP para envío real:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=tu-proveedor-smtp
EMAIL_PORT=587
EMAIL_USE_TLS=1
EMAIL_HOST_USER=tu-usuario
EMAIL_HOST_PASSWORD=tu-secreto
DEFAULT_FROM_EMAIL=Venti <eventos@tu-dominio>
SITE_URL=https://tu-dominio
```

Configura SPF/DKIM y verifica el dominio con el proveedor. Para una prueba autorizada:

```bash
uv run python manage.py send_reminders
```

El trabajador reclama cada recordatorio con bloqueo de fila, conserva intentos y reintenta errores con espera. SMTP no ofrece garantía universal de exactly-once: un fallo después de aceptar un mensaje y antes de registrar éxito podría duplicarlo. Para una garantía más fuerte, integra un proveedor con clave de idempotencia.

## Administración

No se creó un administrador con contraseña predecible. Crea el tuyo:

```bash
uv run python manage.py createsuperuser
```

La inscripción puede ser `unknown`, `open`, `closed`, `soldout` o `waitlist`; solo se presenta como abierta si la fuente o una revisión lo acredita. Luma distingue listas de espera y eventos agotados mediante sus datos públicos de inscripción. El cierre puede cargarse en el admin o extraerse de un campo explícito `registrationEnd`/`registration_deadline`.

## Arquitectura y crecimiento

- `config/`: configuración por entorno, URLs, WSGI/ASGI y Celery.
- `events/models.py`: eventos, temas, comunidades, fuentes, evidencias, patrocinadores y datos privados de usuarios.
- `events/services/`: fetch público, adaptadores, ingestión/deduplicación, rastreo y entrega de recordatorios.
- `events/management/commands/`: importación, investigación y tareas manuales reproducibles.
- `templates/` y `static/`: interfaz renderizada por Django, con JavaScript mínimo y funcionalidad principal sin JS.
- `data/`: copia del directorio e investigación inicial conservada.
- `docs/`: metodología, limitaciones y resultados de verificación.

Los índices cubren fechas, estado/modalidad/ciudad, fuentes pendientes y recordatorios. El listado muestra todos los resultados y precarga relaciones para evitar consultas por tarjeta. Las imágenes reservan sus dimensiones y se cargan de forma diferida; la compresión HTTP reduce el peso del HTML. Escala web y trabajadores por separado; mantén un único programador de la misma agenda. Añade PostgreSQL full-text/trigram y un índice de búsqueda cuando las métricas lo justifiquen.

## Seguridad y límites de producción

Incluye CSRF, autoescape, validación de contraseñas, sesiones HttpOnly, permisos por propietario, límites de intentos de login/registro compartidos en PostgreSQL, CSP, validación de esquema de enlaces, allowlist de hosts de rastreo y rechazo de IPs privadas. En modo producción exige secret y activa cookies Secure, HTTPS y HSTS.

El control de DNS antes de requests reduce SSRF pero no elimina completamente una carrera de DNS rebinding. Despliega el trabajador en una red con salida limitada que no pueda acceder a redes internas/metadata, con credenciales de mínimo privilegio. La base de datos y Redis no deben exponerse a internet.

Antes de publicar: configurar TLS/proxy, hosts/orígenes CSRF, correo, backups/restauración, monitorización y una política de cuentas. Este MVP no incluye verificación de propiedad del correo, recuperación de contraseña ni MFA; añádelas antes de habilitar avisos para usuarios externos. No es una auditoría de seguridad ni una garantía de cobertura de toda internet.

Si `TRUST_PROXY=1`, habilítalo únicamente detrás de un proxy que limpie e imponga las cabeceras. La configuración Compose local conserva DEBUG=1 para abrir HTTP en localhost; usa DEBUG=0 y terminación TLS en producción. Su healthcheck HTTP se debe adaptar a esa terminación y redirección.

## Comprobaciones

```bash
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test events
uv run python manage.py collectstatic --noinput
```

Las pruebas utilizan una base PostgreSQL temporal real. Cubren fechas límite, agrupaciones/filtros, deduplicación, fechas ambiguas, XSS/CSRF, URLs inseguras, propiedad de favoritos/recordatorios, límites de login, ICS, reprogramaciones y envío sin repetición normal.

Las capturas y resultados del navegador se guardan en `.runtime/`; el informe resumido está en `docs/VERIFICACION.md`.
