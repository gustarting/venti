# Venti: repositorio privado de GitHub y publicación automática

El código está preparado para este recorrido:

`Cambio local → commit → push a GitHub → pruebas y generación → Cloudflare Pages`

GitHub conserva el código y ejecuta la automatización. Cloudflare sirve los
archivos públicos. Tu base editorial, investigación, SearXNG, Scrapling y PaddleOCR
siguen en tu equipo. La copia publicada funciona con tu computadora apagada.

No se ha creado un repositorio remoto ni enviado código desde el chat. Los pasos
siguientes los ejecutas con tu cuenta. Tu instalación ya tiene Git y GitHub CLI.

## 1. Una terminal: Ubuntu/WSL

Todos los comandos de esta guía se ejecutan en Ubuntu/WSL. Puedes dejar abiertas
las terminales de Venti y de búsquedas; usa otra terminal para Git. El primer paso
requiere tu base de Venti iniciada, igual que la exportación anterior.

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_github.sh
```

Se actualizan tres salidas:

- `data/public_events.json`: eventos aprobados y los datos que ya se muestran al público.
- `dist/` y `dist.zip`: vista previa y paquete público.
- `private/comunidades.html` y `.md`: directorio del propietario, fuera de Git y de la web.

El snapshot conserva los IDs y las rutas de eventos para mantener los guardados.
Incluye eventos históricos para que las agendas guardadas puedan seguir leyéndolos.
También conserva los alias de duplicados, los temas, patrocinadores y evidencias
que aparecen en las fichas. Excluye borradores, cuentas, contactos privados,
perfiles del directorio, investigación y texto original extraído.

## 2. Iniciar Git solo en la carpeta de la aplicación

```bash
cd /home/gustarting/venti/peru_eventos
git init -b main
```

Configura el nombre y correo que aparecerán en tus commits. Introduce tus datos
cuando cada comando los solicite; puedes usar el correo privado de GitHub de
Settings → Emails si lo prefieres.

```bash
read -r -p "Nombre para tus commits: " VENTI_GIT_NOMBRE
read -r -p "Correo para tus commits: " VENTI_GIT_CORREO
git config --local user.name "$VENTI_GIT_NOMBRE"
git config --local user.email "$VENTI_GIT_CORREO"
```

Selecciona los archivos y comprueba qué vas a subir:

```bash
git add .
.venv/bin/python scripts/verificar_github.py
git status --short
```

El comprobador debe terminar con `Índice revisado`. Si detecta archivos privados,
se detiene y muestra únicamente sus nombres. `.gitignore` excluye `.env`, bases,
`.runtime`, `private`, entornos, el ZIP generado y los archivos de investigación.
Los datos permitidos en `data/` son únicamente `public_events.json`,
`public_site.json` y el manifiesto público de miniaturas `event_image_assets.json`.

Guarda la primera versión:

```bash
git commit -m "Prepara Venti y publicación automática"
```

## 3. Entrar a GitHub y crear el repositorio privado

```bash
gh auth login --hostname github.com --git-protocol https --web --scopes workflow
gh auth setup-git
```

El programa mostrará un código e instrucciones para autorizarlo en el navegador.
Completa ese proceso con tu cuenta. El permiso `workflow` permite subir el archivo
de automatización incluido en `.github/workflows/`.

Si el repositorio todavía no existe, ejecuta:

```bash
gh repo create venti --private --source=. --remote=origin --push
gh repo view --json nameWithOwner,isPrivate,url
```

El último comando debe indicar `isPrivate: true`. Si ya tienes otro repositorio
llamado `venti`, usa otro nombre en el comando de creación, por ejemplo
`venti-eventos`. No actives GitHub Pages: el alojamiento es Cloudflare Pages.

Abre tu repositorio:

```bash
gh repo view --web
```

### Si ya creaste un repositorio vacío en la web de GitHub

En lugar de `gh repo create`, usa este bloque. El repositorio debe estar vacío y
ser privado; evita inicializarlo en GitHub con README o licencia porque ya tienes
una primera versión local.

```bash
read -r -p "URL de tu repositorio privado: " VENTI_GITHUB_URL
git remote add origin "$VENTI_GITHUB_URL"
gh repo view --json nameWithOwner,isPrivate,url
```

Comprueba `isPrivate: true` antes de ejecutar:

```bash
git push -u origin main
```

Si ya existe `origin`, consulta `git remote -v` y usa el remoto correcto; no borres
historial ni uses `--force` para resolver un repositorio que ya tenía contenido.

## 4. Lo que sucede al subirlo por primera vez

En GitHub, abre **Actions → Preparar y publicar Venti**.

La tarea **Verificar y generar la web**:

1. Revisa que no se hayan versionado archivos locales privados.
2. Instala las cuatro dependencias necesarias para renderizar.
3. Ejecuta las pruebas de privacidad y reconstrucción de eventos.
4. Inicia un PostgreSQL temporal y carga `data/public_events.json`.
5. Renderiza las plantillas actuales y crea `dist.zip`.
6. Guarda el paquete como artefacto **venti-web**, disponible durante siete días.

La base temporal no es un servidor de tu web y se elimina al terminar. No recibe
tu contraseña, tu `.env` ni una copia completa de PostgreSQL.

**Actualizar Cloudflare Pages** aparece omitida mientras no configures el proyecto.
Eso es normal: puedes subir y verificar tu código antes de activar la publicación.

Si descargas `venti-web` desde Actions, GitHub entrega un ZIP contenedor. Ábrelo:
dentro está `dist.zip`, que es el paquete que acepta Cloudflare.

## 5. Crear o reutilizar Cloudflare Pages

Este flujo utiliza **Direct Upload + GitHub Actions**. Permite actualizar el mismo
proyecto de Pages que antes recibía tu ZIP manualmente. La conexión se realiza
desde Actions; no necesitas activar también la compilación nativa `Connect to Git`.

Si aún no tienes un proyecto de Pages:

1. Abre Cloudflare → Workers & Pages → Create application → Pages.
2. Elige **Direct Upload / Drag and drop**.
3. Elige un nombre disponible, por ejemplo `perueventos`.
4. Publica el `dist.zip` local preparado en el paso 1.
5. Conserva el **nombre del proyecto** y su dirección HTTPS real.

Si ya lo creaste, conserva ese proyecto y su dirección.

La automatización consulta la rama de producción real de ese proyecto, que puede
llamarse `main` o `production`, y publica en ella. Así actualiza tu dirección pública
existente, sin dejar por error los cambios únicamente en una URL de vista previa.

Si la dirección real es distinta de la propuesta, guárdala localmente y sube el
cambio. Sustituye `NOMBRE-REAL` por el nombre que te asignó Cloudflare:

```bash
cd /home/gustarting/venti/peru_eventos
.venv/bin/python manage.py export_site --site-url https://NOMBRE-REAL.pages.dev
git add data/public_site.json
git commit -m "Configura la dirección pública de Venti"
git push
```

## 6. Activar las publicaciones automáticas

### En Cloudflare

1. Copia el **Account ID** de tu cuenta. Puedes verlo en el panel de Workers &
   Pages o en la URL del panel después de `dash.cloudflare.com/`.
2. Abre tu perfil → API Tokens → Create Token → Custom token.
3. Nombre: `GitHub Venti Pages`.
4. Permiso: **Account → Cloudflare Pages → Edit**.
5. Recursos: incluye únicamente la cuenta donde está tu proyecto.
6. Crea el token y cópialo para guardarlo en GitHub.

No necesitas comprar un dominio ni habilitar permisos de DNS. Guarda el token en
los secretos de GitHub, no en el código ni en el chat.

### En tu repositorio de GitHub

Abre **Settings → Secrets and variables → Actions**.

En **Secrets → New repository secret**, crea:

| Nombre exacto | Valor |
| --- | --- |
| `CLOUDFLARE_ACCOUNT_ID` | Account ID de tu cuenta Cloudflare |
| `CLOUDFLARE_API_TOKEN` | Token que acabas de crear |

Después, en **Variables → New repository variable**, crea:

| Nombre exacto | Valor |
| --- | --- |
| `CLOUDFLARE_PAGES_PROJECT` | Nombre exacto del proyecto, por ejemplo `perueventos` |

La variable lleva solo el nombre: no incluyas `https://` ni `.pages.dev`.
Al añadirla habilitas la tarea de publicación para futuras ejecuciones en `main`.

Para publicar sin hacer otro cambio de código, en Ubuntu/WSL:

```bash
gh workflow run publicar.yml --ref main
gh run list --workflow publicar.yml --limit 5
```

También puedes abrir Actions → Preparar y publicar Venti → **Run workflow** y
seleccionar `main`. Una ejecución terminada antes de configurar los secretos no
publica por sí sola: inicia una nueva ejecución.

## 7. Mejorar el frontend y publicar

Modifica, por ejemplo, `templates/events/home.html`. Revisa el cambio en tu
aplicación local. Después, en Ubuntu/WSL:

```bash
cd /home/gustarting/venti/peru_eventos
git diff -- templates/events/home.html
git add templates/events/home.html
.venv/bin/python scripts/verificar_github.py
git commit -m "Mejora la portada de Venti"
git push
```

GitHub genera las páginas usando las plantillas recién modificadas y los eventos
del snapshot versionado. No necesitas ejecutar la búsqueda ni preparar un ZIP para
una modificación de diseño. Si modificaste también `static/app.css`, selecciónalo
en el mismo `git add`.

También puedes editar una plantilla en GitHub y guardar el commit: el flujo se
ejecutará igualmente. Antes de continuar editando en tu computadora, incorpora
esa modificación con `git pull --ff-only` si tu copia no tiene cambios pendientes.

## 8. Actualizar los eventos y publicar

Si ya modificaste o importaste eventos en tu base local:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_github.sh
git add data/public_events.json data/public_site.json data/event_image_assets.json static/event-images/
.venv/bin/python scripts/verificar_github.py
git diff --cached --stat
git commit -m "Actualiza los eventos publicados"
git push
```

Para consultar también las fuentes antes de generar los archivos, sustituye el
primer script por:

```bash
./scripts/preparar_github.sh --actualizar
```

Las búsquedas se ejecutan en tu equipo y pueden tardar. GitHub no rastrea redes ni
ejecuta OCR en cada push. Solo recibe los resultados públicos que exportaste.
Si Git indica `nothing to commit`, no hay cambios seleccionados que subir.

## 9. Google Analytics, guardados y acceso privado

La URL y el ID público de Analytics quedan en `data/public_site.json`. Si configuras
un ID real, sube ese archivo para conservarlo en futuras publicaciones:

```bash
cd /home/gustarting/venti/peru_eventos
read -r -p "ID real de medición G-: " VENTI_GA4_ID
.venv/bin/python manage.py export_site --ga4-id "$VENTI_GA4_ID"
git add data/public_site.json
git commit -m "Conecta Google Analytics 4"
git push
```

El ID `G-…` es público; no permite leer informes. Los informes requieren tu cuenta
de Google. Cloudflare Web Analytics se activa en tu proyecto Pages como antes.

Los guardados permanecen en el navegador de cada visitante si mantienes la misma
dirección. Tu repositorio privado no hace privada la web: los visitantes reciben
HTML, CSS, JavaScript e información de eventos. El directorio del propietario no
forma parte de la publicación ni del repositorio preparado.

## 10. Comprobar y resolver fallos

```bash
gh run list --workflow publicar.yml --limit 5
```

Desde la pestaña Actions puedes abrir la ejecución y el paso que falló.

- **No hay publicación y la tarea está omitida:** revisa la variable
  `CLOUDFLARE_PAGES_PROJECT`; los pull requests tampoco publican producción.
- **Falta un secreto:** crea los dos nombres exactos del paso 6.
- **Cloudflare no autoriza:** comprueba permiso Pages/Edit, la cuenta elegida y
  que el token no haya vencido.
- **No existe el proyecto:** créalo primero en Pages o corrige su nombre.
- **Se ven eventos antiguos:** regenera y sube `data/public_events.json`; un cambio
  en tu base local no modifica el archivo que ya está en GitHub.
- **Se ve el diseño anterior:** comprueba que Actions terminó correctamente y
  recarga la dirección pública con Ctrl + Shift + R.
- **Un fallo de pruebas o generación:** corrige ese paso; la tarea de publicación
  depende de que la generación termine correctamente.

El repositorio privado está disponible en GitHub Free. Las ejecuciones de Actions
usan la cuota incluida de tu cuenta; revisa su consumo en Billing/Usage y no
actives consumo adicional si quieres mantenerte dentro de la opción gratuita.

Referencias oficiales:

- [Repositorios privados y planes de GitHub](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)
- [Crear un repositorio con GitHub CLI](https://cli.github.com/manual/gh_repo_create)
- [Cloudflare Pages con GitHub Actions](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/)
- [PostgreSQL temporal en GitHub Actions](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers)
