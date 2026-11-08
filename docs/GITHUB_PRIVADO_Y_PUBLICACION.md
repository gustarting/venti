# Venti: GitHub privado y publicación automática en Cloudflare Pages

Actualizado el 7 de noviembre de 2026. Usaremos **Cloudflare Pages**, con una
dirección corta `nombre.pages.dev`, según tu elección.

Nombre propuesto: **`perueventos`**. La dirección sería
`https://perueventos.pages.dev` si Cloudflare la asigna exactamente así. El nombre
no está reservado ni su disponibilidad confirmada: guarda la dirección real que
muestre Cloudflare, que puede incluir un sufijo si el nombre ya está ocupado.

Tu repositorio es [gustarting/venti](https://github.com/gustarting/venti).
La publicación anterior en `wandering-bonus-d16a.lifelong-learning-why.workers.dev`
es un Worker separado. Para obtener `pages.dev`, crearemos un proyecto **Pages**.

El recorrido de esta guía es:

`Cambio local → commit → push a GitHub → pruebas y generación → Cloudflare Pages`

GitHub conserva el código y ejecuta la automatización. Cloudflare sirve los
archivos públicos. Tu base editorial, investigación, SearXNG, Scrapling y PaddleOCR
siguen en tu equipo. La copia publicada funciona con tu computadora apagada.

**Si ya subiste el repositorio, empieza en el paso 4. No repitas `git init` ni
`gh repo create`.** Los pasos 1–3 quedan como referencia para una instalación nueva.

El workflow existente, `.github/workflows/publicar.yml`, **ya publica en Pages**.
Lo conectaremos mediante **Direct Upload + GitHub Actions**. Así aprovechamos la
generación de Venti con PostgreSQL temporal que ya está preparada. No tienes que
crear un programa Worker ni copiar el bloque de publicación Workers de la guía
anterior. La actualización de este documento no crea el proyecto ni lo despliega.

Orden para continuar: **4: revisar Actions → 5: crear Pages y guardar su URL →
6: configurar credenciales y activar la publicación**. Los pasos 7–8 explican
cómo publicar tus siguientes cambios de diseño y eventos.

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
`venti-eventos`. No actives GitHub Pages: el alojamiento estará en Cloudflare.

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

## 4. Revisar la generación en GitHub Actions

**Dónde: navegador, en GitHub.** Ya tienes el repositorio: empieza aquí.

  1. Abre [gustarting/venti](https://github.com/gustarting/venti).
2. Pulsa **Actions** en la barra superior del repositorio.
3. En la columna izquierda, elige **Preparar y publicar Venti**.
4. Abre la ejecución más reciente.
5. Comprueba que **Verificar y generar la web** termina en verde.

Si no hay una ejecución reciente, pulsa **Run workflow**, selecciona la rama
**main** y confirma **Run workflow**. Espera a que termine y abre su resultado.

**Qué hace Actions:** ejecuta la receta de `.github/workflows/publicar.yml`.
Comprueba los archivos versionados, instala las dependencias, prueba la exportación
y levanta un PostgreSQL temporal. Carga `data/public_events.json`, renderiza las
plantillas y genera `dist.zip`. Esa base temporal se elimina al terminar.

**Por qué:** Cloudflare recibirá páginas listas para servir. Tu base editorial y
las herramientas de búsqueda permanecen en tu equipo. El navegador no necesita
conectarse a Django ni a PostgreSQL para consultar la web publicada.

También verás la tarea **Actualizar Cloudflare Pages**. Si aparece gris, con
**Skipped / Omitido**, la generación pudo funcionar pero esa ejecución no publicó.
Es normal mientras falte la variable `CLOUDFLARE_PAGES_PROJECT`. Una ejecución
verde con esta tarea omitida todavía no significa que la web se haya actualizado.

### Obtener el ZIP para la primera publicación

1. Dentro de la ejecución terminada, busca **Artifacts** al final de su resumen.
2. Descarga **venti-web**. Debes estar conectado a GitHub.
3. Abre el ZIP descargado: GitHub entrega un contenedor que incluye **`dist.zip`**.
4. Extrae ese `dist.zip`; será el paquete que subirás en el paso 5.

Los artefactos se conservan siete días. Si ya caducó, inicia una nueva ejecución.
Usa el ZIP de una ejecución correcta de `main`, para publicar la versión prevista.

También puedes generarlo desde Ubuntu/WSL, con tu base local iniciada:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_github.sh
```

El archivo que produce está en
`/home/gustarting/venti/peru_eventos/dist.zip`.

## 5. Crear el proyecto Pages y guardar la dirección corta

### 5.1. Entrar específicamente en Pages

**Dónde: navegador, panel de Cloudflare.**

1. Abre **Workers & Pages** dentro de tu cuenta.
2. Pulsa **Create application**.
3. Si aparece una pantalla centrada en Workers, busca **Continue to Pages**,
   normalmente junto a **Need to use the legacy Pages workflow?**, y entra ahí.
   Según la versión del panel, también puede aparecer una pestaña **Pages**.
4. Dentro de Pages, elige **Direct Upload / Upload assets / Drag and drop your files**.
5. Introduce el nombre del proyecto; prueba primero **`perueventos`**.
6. Sube el **`dist.zip` interno** obtenido en el paso 4 y pulsa **Deploy site**.
7. Comprueba que la dirección de producción termina en **`.pages.dev`**.

**Por qué:** subir archivos desde la pantalla principal de Workers puede volver a
crear una dirección `workers.dev`. Lo que necesitas es un proyecto del producto
**Pages**. El nombre de esta sección puede variar; la dirección final permite
confirmar que elegiste el alojamiento correcto.

Solo se sube la exportación pública. No arrastres la carpeta del repositorio,
`.env`, la base de datos ni el directorio `private/`.

### 5.2. Confirmar el nombre y la URL reales

Anota estos dos datos por separado:

| Dato | Ejemplo, si Cloudflare te asigna estos valores |
| --- | --- |
| Nombre del proyecto Pages | `perueventos` |
| Dirección pública de producción | `https://perueventos.pages.dev` |

Si el nombre está ocupado, puedes intentar `ventiperu` o `agenda-peru`. Son ideas,
no nombres cuya disponibilidad hayamos confirmado. Cloudflare también puede
asignar un sufijo: copia su URL real en lugar de inventar una dirección más corta.

El nombre del proyecto se usa en GitHub para localizar la aplicación. La URL
completa se usa en Venti para construir enlaces absolutos y el sitemap. Copia el
nombre desde el proyecto, sin deducirlo únicamente de la dirección.

**No necesitas comprar dominio, configurar DNS ni contratar un servidor** para
usar el subdominio HTTPS que te entrega Pages.

### 5.3. Por qué usamos Direct Upload y GitHub Actions

**Direct Upload** significa que Cloudflare recibe los archivos ya generados. La
parte automática la ejecutará **GitHub Actions**: cada `push` a `main` generará y
subirá la nueva versión al mismo proyecto Pages.

Elige esta única ruta. La opción **Connect to Git** de Cloudflare es otro sistema
de compilación y no hace falta activarlo junto al nuestro. Nuestra generación ya
incluye el PostgreSQL temporal, las pruebas y la exportación que Venti necesita.

Cloudflare no permite convertir después un proyecto Direct Upload a su integración
Git nativa dentro del mismo proyecto. **Esto no impide las actualizaciones
automáticas desde GitHub Actions** que usamos aquí. Puedes alternar la carga
manual y Wrangler dentro de un proyecto Direct Upload.

Referencia: [Direct Upload y sus modalidades](https://developers.cloudflare.com/pages/get-started/direct-upload/).

### 5.4. Guardar la URL definitiva y subirla a GitHub

**Dónde: una terminal Ubuntu/WSL, con tu base local iniciada.** Pega únicamente la
URL HTTPS de producción cuando se solicite, por ejemplo
`https://perueventos.pages.dev`. Usa la que recibiste realmente en el paso 5.2.

```bash
cd /home/gustarting/venti/peru_eventos
read -r -p "URL HTTPS de producción de tu proyecto Pages: " VENTI_PAGES_URL
.venv/bin/python manage.py export_site --site-url "$VENTI_PAGES_URL"
git diff -- data/public_site.json
git status --short
```

El comando guarda la URL en `data/public_site.json` y regenera `dist/` y `dist.zip`.
La primera copia subida manualmente puede contener la URL propuesta antes de este
ajuste; la primera publicación automática la sustituirá por la versión corregida.
Si el exportador falla al conectar a la base local, inicia la base antes de continuar.

Para subir la configuración y esta guía:

```bash
git add data/public_site.json docs/GITHUB_PRIVADO_Y_PUBLICACION.md
.venv/bin/python scripts/verificar_github.py
git diff --cached --stat
git commit -m "Documenta Cloudflare Pages y configura la URL pública"
git push
```

Si otro cambio ya dejó esos archivos exactamente iguales, `nothing to commit`
significa que no hay una modificación nueva que guardar. Revisa que GitHub tenga
la URL correcta antes de activar la publicación.

**Por qué:** cambiar la dirección en Cloudflare no actualiza automáticamente el
sitemap generado por Venti. Versionar este archivo conserva la URL elegida en las
siguientes publicaciones. El directorio generado `dist/` no se sube a Git: Actions
lo reconstruye a partir del código y del catálogo público versionados.

## 6. Conectar GitHub Actions con Pages

El workflow existente ya tiene la tarea **Actualizar Cloudflare Pages**, el comando
`pages deploy` y el lector de rama `scripts/cloudflare_target.py`. Para este flujo
no hace falta crear `wrangler.json` ni reemplazar la tarea por una de Workers.
Si tu copia del workflow muestra **Actualizar Cloudflare Workers**, esa copia no
corresponde a la configuración Pages descrita aquí: revisa el archivo antes de
activar la publicación. Cambiar solo los secretos no convierte un workflow Workers.

### 6.1. Copiar el Account ID en Cloudflare

**Dónde: navegador, panel de Cloudflare.**

1. Entra en la cuenta donde acabas de crear el proyecto Pages.
2. Copia el **Account ID**, identificador de 32 caracteres hexadecimales. En
   **Workers & Pages → Account Details**, pulsa el botón de copia de **Account ID**.
   También puedes abrir la búsqueda del panel con **Ctrl + K**, escribir
   **Copy account ID** y seleccionar ese resultado.
3. Consérvalo para introducirlo en GitHub en el paso 6.3.

**Por qué:** identifica la cuenta propietaria. No es el nombre del proyecto,
`lifelong-learning-why`, tu dirección de correo ni un Zone ID. Para esta publicación
no necesitas añadir un dominio a tu cuenta.

Ayuda oficial: [encontrar el Account ID](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 6.2. Crear un token con el permiso de Pages

**Dónde: navegador, Cloudflare.**

1. Abre **My Profile → API Tokens**, o el apartado **Account API tokens** de tu cuenta.
2. Pulsa **Create Token → Custom Token → Get started**.
3. Nombre sugerido: **`GitHub Venti Pages`**.
4. En **Permissions**, selecciona **Account → Cloudflare Pages → Edit**.
5. En **Account Resources**, selecciona **Include → Specific account** y la cuenta
   del paso 6.1.
6. Revisa el resumen, crea el token y copia su valor para guardarlo en GitHub.

**Por qué:** autorizas a GitHub a actualizar Pages dentro de esa cuenta. Ese permiso
no se limita a un único proyecto Pages; limita la cuenta elegida y conserva el
repositorio accesible solo a personas de confianza. No hace falta usar la Global
API Key ni dar permisos de DNS o de administración de Workers.

Si ya habías creado un token solo para Workers, crea este token de Pages o ajusta
su permiso. No añadas las credenciales al código, a `.env.example` ni al chat.

Referencia: [credenciales para publicar Pages desde GitHub Actions](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/).

### 6.3. Guardar dos secretos en tu repositorio privado

**Dónde: navegador, GitHub.**

1. Abre [gustarting/venti](https://github.com/gustarting/venti).
2. Pulsa **Settings** del repositorio, en su barra superior.
3. En el menú izquierdo, abre **Secrets and variables → Actions**.
4. En la pestaña **Secrets**, pulsa **New repository secret**.
5. Introduce **Name** y **Secret** con los datos de la primera fila y pulsa **Add secret**.
6. Repite para la segunda fila. Si ya existen, actualiza sus valores.

| Name: nombre exacto | Secret: valor |
| --- | --- |
| `CLOUDFLARE_ACCOUNT_ID` | Account ID de 32 caracteres, copiado en 6.1 |
| `CLOUDFLARE_API_TOKEN` | Valor del token de Pages creado en 6.2 |

Estos son los ajustes **del repositorio**, no los de tu perfil personal de GitHub.
Los secretos quedan fuera de los archivos y el workflow los recibe al publicar.

### 6.4. Crear la variable con el nombre del proyecto

En la misma pantalla **Secrets and variables → Actions**:

1. Cambia a la pestaña **Variables**.
2. Pulsa **New repository variable**.
3. Introduce el nombre y el valor de esta tabla y guarda.

| Name: nombre exacto | Value: valor |
| --- | --- |
| `CLOUDFLARE_PAGES_PROJECT` | Nombre real del proyecto Pages del paso 5.2; por ejemplo, `perueventos` |

El valor lleva **solo el nombre del proyecto**. No pongas `https://`, `.pages.dev`,
una ruta ni el nombre del Worker anterior. La variable `CLOUDFLARE_WORKERS_DEPLOY`
de la guía anterior no interviene en el workflow Pages.

**Por qué:** esta variable indica el destino y habilita la tarea de publicación.
Se crea después de preparar la URL y los secretos. Si no existe o está vacía,
GitHub comprueba y genera el sitio, pero omite la publicación.

### 6.5. Ejecutar la primera publicación automática

**Dónde: navegador, GitHub.**

1. Abre **Actions → Preparar y publicar Venti**.
2. Pulsa **Run workflow** y selecciona **main**.
3. Confirma **Run workflow** y abre la ejecución nueva.
4. Espera a que terminen en verde **Verificar y generar la web** y
   **Actualizar Cloudflare Pages**.
5. Abre la dirección de producción `https://TU-DIRECCION-REAL.pages.dev` del paso 5.2.

También puedes iniciar y consultar la ejecución en Ubuntu/WSL:

```bash
cd /home/gustarting/venti/peru_eventos
gh workflow run publicar.yml --ref main
gh run list --workflow publicar.yml --limit 5
```

**Por qué:** añadir un secreto o variable no repite una ejecución terminada. Esta
nueva ejecución obtiene los datos de configuración y publica el paquete generado.
A partir de aquí, los siguientes `git push` a `main` inician el mismo recorrido.

Nuestra automatización consulta la **rama de producción del proyecto Pages** antes
de publicar. Puede llamarse `production` o `main`. No hace falta cambiarla: aunque
el código venga de `main` en GitHub, el comando usa la rama que realmente actualiza
la URL pública, para no dejar los cambios solo en una dirección de vista previa.

### 6.6. Verificar la web antes de compartir la nueva dirección

Comprueba en el navegador:

- La portada, un filtro y una ficha de evento abren correctamente.
- Guardar un evento lo añade a **Mi agenda**; al recargar en el mismo navegador sigue allí.
- Una ruta inexistente muestra la página 404.
- `/robots.txt` y `/sitemap.xml` usan tu dirección definitiva de Pages.
- Las rutas `/private/comunidades.html` y `/.env` devuelven 404. El código del
  exportador ya excluye esos archivos; esta comprobación confirma la publicación.

Abre la URL estable de producción que anotaste. Una dirección de una versión o
una rama, como `identificador.proyecto.pages.dev`, es una vista previa.

### 6.7. Qué hacer con la dirección anterior en workers.dev

Mantén el Worker anterior hasta comprobar la nueva web. Después comparte únicamente
la dirección Pages. Si ya repartiste la antigua, puedes sustituir su contenido
por una redirección hacia Pages conservando las rutas; no se configura sola al
crear Pages. Si no la compartiste, puedes retirar ese Worker tras la comprobación.

**Guardados:** al pasar de `workers.dev` a `pages.dev` cambia el origen del sitio.
Los eventos guardados en el navegador bajo la dirección anterior no se trasladan
solos. Mantén estable la nueva dirección y los IDs de los eventos para conservar
los guardados que se hagan desde Pages. Incluso una redirección no migra el
almacenamiento del navegador de un dominio a otro.

## 7. Publicar una mejora del frontend

**Dónde: tu editor y una terminal Ubuntu/WSL.** Una vez completado el paso 6:

1. Modifica, por ejemplo, `/home/gustarting/venti/peru_eventos/templates/events/home.html`.
2. Revisa el cambio en tu aplicación local.
3. Ejecuta:

```bash
cd /home/gustarting/venti/peru_eventos
git diff -- templates/events/home.html
git add templates/events/home.html
.venv/bin/python scripts/verificar_github.py
git diff --cached --stat
git commit -m "Mejora la portada de Venti"
git push
```

4. Comprueba Actions y abre la dirección Pages cuando ambas tareas estén verdes.

Si también cambiaste `/home/gustarting/venti/peru_eventos/static/app.css`, inclúyelo
en `git add`. Selecciona solo los archivos de ese cambio y revisa el contenido
preparado con `git diff --cached` antes de guardar el commit.

**Por qué:** Actions renderiza las plantillas recién subidas y utiliza el catálogo
público versionado. Para modificar el diseño no necesitas rastrear las fuentes ni
subir un ZIP manual. Evita mantener una segunda copia del diseño editada por
separado en Cloudflare: GitHub debe conservar la versión que vas a publicar.

También puedes editar en GitHub. Antes de seguir trabajando en tu equipo, incorpora
esos cambios con `git pull --ff-only` si tu copia está limpia. Si tienes cambios
locales, revísalos y guárdalos primero; no uses `--force` ni borres trabajo para sincronizar.

## 8. Publicar nuevos eventos

**Dónde: una terminal Ubuntu/WSL, con tu base local iniciada.**

Después de importar o modificar eventos en tu base:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_github.sh
git add data/public_events.json data/public_site.json data/event_image_assets.json static/event-images/
.venv/bin/python scripts/verificar_github.py
git diff --cached --stat
git commit -m "Actualiza los eventos publicados"
git push
```

Si además quieres consultar las fuentes antes de generar la exportación,
sustituye `./scripts/preparar_github.sh` por:

```bash
./scripts/preparar_github.sh --actualizar
```

**Por qué:** la base local contiene tu trabajo editorial; GitHub recibe un snapshot
limitado a los datos públicos. Modificar PostgreSQL no cambia la web hasta exportar
y subir esos resultados. Las búsquedas, el navegador y OCR siguen ejecutándose en
tu equipo, sin añadir ese trabajo a cada publicación de diseño.

Conserva los IDs existentes. Si `git commit` indica `nothing to commit`, no hay
cambios nuevos seleccionados; no necesitas crear una versión vacía.

## 9. Analítica privada y archivos del propietario

### Cloudflare Web Analytics

**Dónde: navegador, en tu proyecto Pages.**

1. Abre **Workers & Pages → tu proyecto Pages → Metrics**.
2. Busca **Web Analytics → Enable** y actívalo.
3. Publica de nuevo con **Run workflow**, como en 6.5, para incorporar la medición.
4. Consulta los informes entrando en tu cuenta de Cloudflare.

Pages incorpora la etiqueta al habilitar esta integración; evita pegar además una
segunda copia manual. El exportador ya permite los dominios de Cloudflare Analytics
en su política de seguridad. Comprueba la medición en la versión publicada.

Referencia: [Web Analytics en Pages](https://developers.cloudflare.com/pages/how-to/web-analytics/).

### Google Analytics 4

Cuando tengas tu ID real `G-…`, configura la URL Pages como dirección del flujo web
en Google Analytics. En Ubuntu/WSL:

```bash
cd /home/gustarting/venti/peru_eventos
read -r -p "ID real de medición de Google Analytics, G-…: " VENTI_GA4_ID
.venv/bin/python manage.py export_site --ga4-id "$VENTI_GA4_ID"
git add data/public_site.json
.venv/bin/python scripts/verificar_github.py
git commit -m "Conecta Google Analytics 4"
git push
```

El ID `G-…` es público y no permite leer tus informes. El acceso a los informes
se controla con tu cuenta de Google. Configura la medición preparada por Venti
una sola vez; no añadas además otro código de GA4 o Tag Manager para la misma
propiedad sin revisar qué se está enviando.

### Código privado frente a web pública

GitHub puede mantener el repositorio privado y Cloudflare entregar la web al público.
Los visitantes pueden ver los archivos y datos públicos que recibe su navegador.
Por eso la exportación excluye `.env`, cuentas, investigación y el directorio privado.

Las comunidades del propietario siguen en
`/home/gustarting/venti/peru_eventos/private/comunidades.html` y
`/home/gustarting/venti/peru_eventos/private/comunidades.md`, fuera de Git y de la
exportación. Se actualizan mediante tus comandos locales. Ocultar un enlace o
poner una regla en `robots.txt` no convertiría un archivo publicado en privado.

## 10. Prácticas de publicación y solución de problemas

### Rutina recomendada

- Usa GitHub como historial de código y catálogo público. Revisa `git diff --cached`
  y ejecuta el comprobador de privacidad antes de cada commit.
- Publica por una sola automatización. El workflow actual solo despliega desde
  `main`, tras generar y probar la web. Los pull requests no despliegan producción.
- Usa un token de Pages limitado a la cuenta necesaria y guárdalo en GitHub Secrets.
  Revócalo y sustitúyelo si deja de estar bajo tu control.
- Conserva en la exportación `_headers`, `_redirects` y `404.html`. El exportador
  configura la política de seguridad, la caché y las redirecciones de duplicados.
  No elimines esas protecciones para resolver un fallo visual sin revisar su causa.
- Conserva la dirección Pages y los IDs de eventos para que funcionen los guardados.
- Mantén una copia de seguridad de tu base editorial local: el snapshot público no
  es una copia completa de tu investigación ni de PostgreSQL.

Las solicitudes de archivos estáticos en Pages son gratuitas y sin límite de
solicitudes; añadir Functions u otros servicios tiene sus propias cuotas. Consulta
[la distinción entre estáticos y Functions](https://developers.cloudflare.com/pages/functions/pricing/).
GitHub Actions tiene una cuota independiente en repositorios privados: revisa
**Billing / Usage** y evita activar consumo de pago si quieres usar solo lo incluido.

### Consultar el resultado

```bash
cd /home/gustarting/venti/peru_eventos
gh run list --workflow publicar.yml --limit 5
```

Abre la ejecución en Actions y localiza el primer paso rojo. Una publicación que
falla en las pruebas o en la generación deja disponible la versión anterior.

| Lo que observas | Qué revisar |
| --- | --- |
| La URL termina en `workers.dev` | Estás viendo el Worker anterior. Abre o crea el proyecto Pages del paso 5. |
| Pages asignó un sufijo al nombre | Usa su URL real y guarda esa URL en `data/public_site.json`; la dirección sin sufijo puede estar ocupada. |
| Actualizar Cloudflare Pages está omitida | Variable `CLOUDFLARE_PAGES_PROJECT`, ejecución en `main` y generación previa correcta. |
| La tarea dice Actualizar Cloudflare Workers | Estás usando un workflow distinto al Pages descrito en esta guía. Revisa el archivo antes de configurar credenciales. |
| Falta un secreto | Nombres y valores exactos del paso 6.3, en Settings del repositorio. |
| Cloudflare devuelve un error de autorización | Permiso Cloudflare Pages/Edit, cuenta seleccionada, Account ID y vigencia del token. |
| No se puede consultar el proyecto | Nombre real del proyecto Pages y Account ID. El nombre del Worker no sirve aquí. |
| Cambió una vista previa pero no la web principal | Usa el lector `scripts/cloudflare_target.py` del workflow para publicar en la rama de producción real. |
| Cloudflare recibió el ZIP incorrecto | Sube `dist.zip`, extraído del ZIP contenedor que entrega GitHub. |
| La carga manual supera el límite | Drag and drop admite hasta 1.000 archivos y 25 MiB por archivo. Wrangler admite más archivos; consulta Direct Upload para publicar por CLI. |
| Los eventos siguen antiguos | Exporta y sube `data/public_events.json`; un cambio únicamente en la base local no llega a GitHub. |
| El diseño sigue antiguo | Revisa que ambas tareas estén verdes y recarga con Ctrl + Shift + R. Los archivos estáticos pueden seguir en caché hasta una hora. |
| La agenda de Workers aparece vacía en Pages | Es otro origen; sus guardados no se trasladan automáticamente. |

### Volver a una publicación que funcionaba

**Dónde: Cloudflare → tu proyecto Pages → Deployments.** Abre el menú de una
publicación anterior correcta de producción y selecciona **Rollback to this deployment**.
Las vistas previas no son candidatas a ese rollback de producción.

Después corrige o revierte el cambio correspondiente en GitHub y publica de nuevo.
El rollback de Cloudflare no modifica el repositorio: si vuelves a desplegar el
código defectuoso, el problema puede reaparecer.

Referencia: [volver a una versión anterior en Pages](https://developers.cloudflare.com/pages/configuration/rollbacks/).
