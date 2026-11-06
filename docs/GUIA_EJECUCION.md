# Ejecutar Venti en Windows con WSL

La versión pública del 6/11/2026 se exporta a Cloudflare Pages, con guardados sin
cuenta y directorio privado. Las rutas de cuenta y comunidades descritas en
apartados históricos ya no están activas públicamente. Sigue la
[guía actual de publicación y analítica](PUBLICACION_CLOUDFLARE_Y_ANALYTICS.md).

Esta guía corresponde a la copia preparada en `/home/gustarting/venti/peru_eventos`.
Usa Django, plantillas HTML, CSS y PostgreSQL. La página se renderiza en Django;
no necesita un comando de compilación de frontend para abrirse en desarrollo.

La secuencia breve con **terminal 1 (web), terminal 2 (SearXNG), terminal 3
(búsqueda y rastreo)** y el funcionamiento del contador está en
[GUIA_RAPIDA.md](GUIA_RAPIDA.md).

## 1. Abrir Ubuntu

Abre Windows Terminal o PowerShell y ejecuta:

```powershell
wsl -d Ubuntu
```

`wsl` abre Windows Subsystem for Linux. `-d Ubuntu` selecciona la distribución
Ubuntu. Si ya tienes una terminal de Ubuntu abierta, continúa con el siguiente paso.
Los comandos siguientes se ejecutan dentro de Ubuntu, con tu usuario habitual.

## 2. Entrar al proyecto

```bash
cd /home/gustarting/venti/peru_eventos
pwd
```

`cd` cambia el directorio de trabajo. `pwd` muestra el directorio actual: debe
imprimir `/home/gustarting/venti/peru_eventos`.

La ruta `\\wsl$\Ubuntu\home\gustarting\venti\peru_eventos` sirve para navegar desde
el Explorador de Windows. Dentro de Ubuntu se utiliza la ruta Linux anterior.

## 3. Iniciar el proyecto

```bash
./scripts/dev.sh
```

`./` indica una ruta relativa al directorio actual. `scripts/dev.sh` es el script
de arranque. En esta copia existen `.env`, `.venv` y el PostgreSQL local de
`.runtime/`; el script utiliza esa configuración.

Deja esta terminal abierta. El servidor ocupa la terminal para mostrar errores,
solicitudes y cambios detectados. Al finalizar el arranque aparece un mensaje
similar a:

```text
Starting development server at http://0.0.0.0:8000/
```

Si aparece `No migrations to apply`, las tablas ya están actualizadas.
Si una importación indica cero duplicados, no encontró nuevos anuncios que relacionar.

## 4. Abrir la página

Abre el navegador de Windows y visita:

- Agenda: http://localhost:8000/
- Comunidades y fuentes: http://localhost:8000/comunidades/
- Estado del servicio: http://localhost:8000/health/
- Administración: http://localhost:8000/admin/

`localhost` identifica tu equipo y `8000` es el puerto de la web. `0.0.0.0`
indica que Django escucha en todas las interfaces IPv4 de WSL; usa `localhost`
en el navegador. PostgreSQL escucha en `127.0.0.1:55432` y es un servicio separado.

## 5. Qué hace el script

Las siguientes operaciones se ejecutan en orden. No necesitas ejecutarlas otra
vez después de iniciar `./scripts/dev.sh`.

| Operación | Explicación |
|---|---|
| `set -eu` | Detiene el script cuando falla un comando o se usa una variable no definida. |
| `cd "$(dirname "$0")/.."` | Obtiene la carpeta del script y entra en la raíz del proyecto. |
| `command -v uv` | Busca el gestor de dependencias `uv`; si falta en el PATH, prueba `/home/gustarting/.local/bin/uv`. |
| `"$VENTI_UV" sync --frozen --extra ocr` | Sincroniza `.venv`, incluido OCR, con las versiones de `uv.lock`, sin actualizar ese archivo. Puede descargar paquetes si faltan. |
| Comprobación de `.env` | Exige el archivo de configuración que Django lee automáticamente. |
| `VENTI_ROOT=$(pwd)` | Guarda la ruta absoluta del proyecto en una variable. |
| `export LD_LIBRARY_PATH="..."` | Permite que el PostgreSQL incluido encuentre sus bibliotecas compartidas. |
| `pg_ctl ... status` | Comprueba si el PostgreSQL de `.runtime/pgdata` está iniciado. |
| `pg_ctl ... start` | Inicia ese PostgreSQL si está detenido. |
| `.venv/bin/python manage.py migrate` | Aplica las migraciones: crea o actualiza las tablas según los cambios definidos en el proyecto. |
| `.venv/bin/python manage.py import_directory` | Importa las comunidades, fuentes y eventos históricos del proyecto anterior. |
| `.venv/bin/python manage.py add_national_sources` | Registra las fuentes nacionales adicionales incluidas en el comando. |
| `.venv/bin/python manage.py import_research` | Importa la investigación nacional, las convocatorias y sus fechas originales de consulta; conserva los hallazgos pendientes. |
| `.venv/bin/python manage.py import_snapshot` | Restaura las evidencias y datos públicos consultados que se incluyen en el proyecto. No realiza una búsqueda nueva. |
| `.venv/bin/python manage.py reconcile_events` | Relaciona anuncios duplicados y conserva sus IDs, evidencias y datos privados asociados. |
| `.venv/bin/python manage.py import_discovery` | Carga los hallazgos de plataformas conservando los eventos existentes y distinguiendo ciudades. |
| `.venv/bin/python manage.py import_discovery --path data/luma_map_review.json --refresh-existing` | Aplica la revisión incluida de Luma cuando tiene evidencia más reciente. |
| `.venv/bin/python manage.py import_enrichment` | Carga las comunidades, fuentes, relaciones y eventos de la ampliación incluida. |
| `exec .venv/bin/python manage.py runserver 0.0.0.0:8000` | Reemplaza el proceso del script por el servidor de desarrollo de Django y sirve la web en el puerto 8000. |

`.venv/bin/python` es el Python del entorno del proyecto. Usar esa ruta evita
necesitar `source .venv/bin/activate`. `manage.py` es la entrada a los comandos
de Django y a los comandos personalizados de esta aplicación.

Las importaciones pueden repetirse: buscan registros existentes para actualizarlos
o reutilizarlos. Abrir la web tampoco vuelve a investigar internet por sí mismo.

## 6. Cómo se renderiza una página

1. El navegador solicita, por ejemplo, `/` o `/?city=Lima`.
2. Django resuelve la URL y ejecuta la vista correspondiente.
3. La vista consulta PostgreSQL y aplica fechas, filtros y ordenamiento.
4. Django combina esos datos con las plantillas de `templates/` y devuelve HTML.
5. El navegador dibuja el HTML y carga CSS y JavaScript de `static/`.

Al editar Python, el servidor de desarrollo suele reiniciarse automáticamente.
Al editar HTML o CSS, recarga el navegador; usa `Ctrl+F5` si conserva estilos antiguos.

## 7. Detener y volver a iniciar

Presiona `Ctrl+C` en la terminal del servidor para detener Django. Esto deja
PostgreSQL iniciado. Para volver a abrir la web:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/dev.sh
```

Si solamente detuviste Django y PostgreSQL sigue activo, también puedes ejecutar:

```bash
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

Después de cerrar o reiniciar WSL, utiliza `./scripts/dev.sh` para iniciar también
la base de datos cuando haga falta. Los datos quedan en disco en `.runtime/pgdata`.

## 8. Comandos opcionales

Ejecuta estos comandos desde otra terminal de Ubuntu, dentro de la carpeta del
proyecto. PostgreSQL debe estar iniciado para los comandos que usan la base.

```bash
.venv/bin/python manage.py check
```

Revisa problemas de configuración y de modelos. No sustituye una comprobación de
conexión a la base de datos.

```bash
.venv/bin/python manage.py createsuperuser
```

Crea un usuario administrador solicitando sus credenciales. Luego puedes ingresar
en http://localhost:8000/admin/. No hace falta para visitar la agenda pública.

```bash
.venv/bin/python manage.py crawl_sources --workers 3 --pages 4
```

Ejecuta un rastreo real de las fuentes públicas habilitadas y guarda los resultados.
`--workers 3` permite hasta tres trabajos en paralelo; `--pages 4` limita el
presupuesto de páginas por fuente. Consulta fuentes registradas, respeta robots
y puede informar bloqueos o páginas sin fechas extraíbles. Puede tardar.

Abrir la web con `dev.sh` no inicia Redis, el worker ni Celery Beat. Esos servicios
son necesarios para revisar fuentes automáticamente cada 48 horas y procesar
recordatorios periódicos. La configuración local de correo utiliza consola.
La alternativa Docker Compose y la configuración SMTP están en `README.md`.

## 9. Solucionar errores frecuentes

### Connection refused en 127.0.0.1:55432

El servidor PostgreSQL configurado no acepta conexiones en ese momento. Si Django
está abierto, detenlo con `Ctrl+C` y ejecuta `./scripts/dev.sh` desde la carpeta del
proyecto. El script debe iniciar PostgreSQL antes de Django.

Para comprobar o iniciar solamente el PostgreSQL de esta copia:

```bash
cd /home/gustarting/venti/peru_eventos
export VENTI_ROOT="$(pwd)"
export LD_LIBRARY_PATH="$VENTI_ROOT/.runtime/postgres/usr/lib/x86_64-linux-gnu"
.runtime/postgres/usr/lib/postgresql/16/bin/pg_ctl -D .runtime/pgdata status
```

`status` muestra si está iniciado. Si indica `no server running`, ejecuta:

```bash
.runtime/postgres/usr/lib/postgresql/16/bin/pg_ctl \
  -D .runtime/pgdata \
  -l .runtime/postgres.log \
  -o "-p 55432 -h 127.0.0.1 -k $VENTI_ROOT/.runtime" \
  start
```

| Opción | Explicación |
|---|---|
| `-D .runtime/pgdata` | Selecciona el directorio existente que contiene la base de datos. |
| `-l .runtime/postgres.log` | Guarda el registro de arranque del servidor. |
| `-o "..."` | Pasa las opciones siguientes al proceso PostgreSQL. |
| `-p 55432` | Selecciona el puerto configurado en esta copia. |
| `-h 127.0.0.1` | Escucha conexiones TCP únicamente en la interfaz local IPv4. |
| `-k "$VENTI_ROOT/.runtime"` | Guarda el socket Unix en la carpeta local del proyecto. |
| `start` | Solicita iniciar PostgreSQL y espera el resultado. |

Si falla, consulta el registro:

```bash
tail -n 50 .runtime/postgres.log
```

`tail -n 50` muestra las últimas 50 líneas. Cambiar el puerto a `5432` no inicia
un servidor ni traslada los datos existentes. No uses `sudo` para ejecutar este
PostgreSQL preparado para tu usuario.

### Error: That port is already in use

Ya hay un proceso escuchando en el puerto web 8000. Prueba abrir
http://localhost:8000/; si es otra copia del proyecto, puedes utilizarla o detenerla
con `Ctrl+C` en su terminal. Como alternativa, con PostgreSQL activo:

```bash
.venv/bin/python manage.py runserver 0.0.0.0:8001
```

Abre entonces http://localhost:8001/. Esto cambia el puerto web; el de PostgreSQL
sigue siendo 55432.

### Permission denied al ejecutar dev.sh

```bash
chmod u+x scripts/dev.sh
./scripts/dev.sh
```

`chmod u+x` da permiso de ejecución al propietario del archivo. En la copia
preparada este permiso ya está configurado.

### Falta .env o .runtime

Esta guía de arranque directo depende de la copia preparada. Si trasladaste el
proyecto sin esos archivos, sigue la instalación reproducible de `README.md`:
configura un PostgreSQL y sus credenciales, o utiliza Docker Compose. No reemplaces
el `.env` existente con el de ejemplo para resolver un error de conexión.

El servidor `runserver` es para desarrollo local. Para publicar la web, el proyecto
incluye Gunicorn y Docker Compose; también requiere la configuración del dominio,
HTTPS y demás variables de producción descritas en `README.md`.
