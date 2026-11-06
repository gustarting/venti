# Publicar Venti y consultar estadísticas privadas

Para subir el código a un repositorio privado y publicar automáticamente con cada
push, sigue [GitHub privado y publicación automática](GITHUB_PRIVADO_Y_PUBLICACION.md).
El ZIP manual de esta guía sigue disponible y el flujo de GitHub puede actualizar
el mismo proyecto de Pages creado mediante Direct Upload.

La web pública es una agenda estática: eventos con filtros, fichas y Mi agenda sin
cuenta. Cloudflare Pages sirve los archivos. Tu PostgreSQL, SearXNG, Scrapling,
PaddleOCR y directorio de investigación permanecen en Ubuntu/WSL. No necesitas
mantener tu computadora encendida para que una versión ya publicada siga visible.

El nombre propuesto es `perueventos.pages.dev`. Se confirma al crear el proyecto;
si está ocupado, prueba `ventiperu`, `venti-eventos-peru` o `agenda-tech-peru`.
No se ha reservado ni publicado ese nombre desde este chat.

## 1. Preparar el ZIP en Ubuntu/WSL

Con PostgreSQL iniciado mediante tu terminal habitual de Venti:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_publicacion.sh
```

Se generan:

- `dist.zip`: el paquete que se sube a Cloudflare.
- `dist/`: los mismos archivos públicos, para vista previa.
- `private/comunidades.html` y `private/comunidades.md`: directorio privado,
  actualizado desde la base de datos, con permisos de lectura/escritura del dueño.

El ZIP se construye desde una lista explícita de datos y archivos públicos. No
incluye `.env`, PostgreSQL, cuentas, investigación, candidatos, originales extraídos
ni el directorio privado. Tampoco contiene rutas públicas de comunidades o login.

Para abrirlo desde el Explorador de Windows, pega esta ruta en su barra:

```text
\\wsl.localhost\Ubuntu\home\gustarting\venti\peru_eventos
```

Si tu distribución tiene otro nombre, sustituye `Ubuntu` por ese nombre.

## 2. Crear el proyecto gratuito de Cloudflare Pages

1. Crea tu cuenta en [Cloudflare](https://dash.cloudflare.com/).
2. Entra en **Workers & Pages** y crea una aplicación de **Pages**.
3. Selecciona la opción **Direct Upload / Drag and drop** para subir archivos ya
   preparados. No necesitas conectar GitHub ni ejecutar Django en Cloudflare.
4. Escribe el nombre del proyecto. Prueba `perueventos` si está disponible.
5. Arrastra **`dist.zip`** y publica. El ZIP ya tiene `index.html` en la raíz.
6. Abre la dirección HTTPS que devuelve Cloudflare y verifica filtros y Mi agenda.

Usa el proyecto de Pages para cada actualización posterior; no crees uno nuevo
cada día. La publicación se realiza dentro de tu cuenta. No compartas contraseñas
ni tokens en el chat.

Si Cloudflare asigna un nombre diferente, conserva la URL real con:

```bash
.venv/bin/python manage.py export_site --site-url https://NOMBRE-REAL.pages.dev
```

Sustituye el ejemplo por la dirección que te muestre Cloudflare y sube el nuevo ZIP.
Esto actualiza las URL del sitemap.

Referencia: [Direct Upload de Cloudflare Pages](https://developers.cloudflare.com/pages/get-started/direct-upload/).

## 3. Activar Cloudflare Web Analytics

1. En tu proyecto de Pages, abre **Metrics**.
2. Pulsa **Enable** en **Web Analytics**.
3. Publica otra vez el ZIP en ese mismo proyecto: Cloudflare añade su etiqueta en
   la siguiente publicación.
4. Consulta los resultados desde **Web Analytics** en tu cuenta de Cloudflare.

El paquete permite la etiqueta oficial en su política de seguridad. No hay un
contador público ni un panel de estadísticas dentro de Venti. Web Analytics puede
tardar unos minutos en mostrar datos y no es un conteo exacto de conexiones abiertas.

Referencia: [activar Web Analytics en Pages](https://developers.cloudflare.com/pages/how-to/web-analytics/).

## 4. Crear tu Google Analytics 4 gratuito

La versión estándar de Google Analytics tiene una opción gratuita; Analytics 360
es el producto empresarial de pago. Para los informes descritos aquí basta GA4
estándar. No necesitas contratar anuncios ni conectar Google Ads.

1. Entra en [Google Analytics](https://analytics.google.com/) con la cuenta de
   Google que usarás como propietario.
2. Si es tu primera cuenta, inicia la configuración y crea una cuenta llamada
   **Venti**.
3. Crea una **propiedad GA4** llamada **Venti**. Selecciona **Perú / Lima (GMT-05)**
   como zona horaria y **PEN** como moneda, si las opciones están disponibles.
4. Completa los datos de tu proyecto y elige el objetivo de comprender el tráfico
   de tu sitio. Acepta las condiciones que correspondan a tu cuenta.
5. Crea un flujo de datos de tipo **Web** con la URL HTTPS real que te haya dado
   Cloudflare Pages. Nombre del flujo: **Venti web**.
6. Abre **Administrar → Recogida y modificación de datos → Flujos de datos → tu
   flujo Web**. Copia el **ID de medición**, que empieza por `G-`.

Los nombres de los menús pueden variar ligeramente según el idioma del panel.
El ID `G-…` identifica el destino de las mediciones; no es una contraseña ni
permite consultar tus informes. Los informes requieren acceso a tu cuenta y
propiedad de Analytics. Mantén el acceso de esa propiedad solo para ti.

Referencias: [Google Analytics gratuito](https://marketingplatform.google.com/about/analytics/),
[configuración oficial de GA4](https://support.google.com/analytics/answer/9304153?hl=es).

## 5. Conectar tu ID real y empezar a medir

Ejecuta en Ubuntu/WSL, reemplazando el ejemplo completo por tu ID:

```bash
cd /home/gustarting/venti/peru_eventos
.venv/bin/python manage.py export_site --ga4-id G-TUIDREAL
```

Sube el nuevo `dist.zip` al **mismo proyecto** de Cloudflare Pages. El identificador
queda guardado en `data/public_site.json`, por lo que las siguientes exportaciones
lo conservan. La etiqueta funciona en la web publicada; no mide las vistas previas
en `localhost` o `127.0.0.1`.

Sin un ID real, el paquete no carga Google Analytics ni inventa datos de medición.
No pegues el ID numérico de propiedad, una clave de API o una contraseña: usa el
ID del flujo Web que empieza por `G-`.

Para comprobarlo, visita tu web publicada desde otro navegador y consulta
**Informes → Tiempo real** en Google Analytics. Espera unos minutos. Un bloqueador
de analítica o de anuncios puede impedir que esa visita se mida.

## 6. Lo que puedes ver gratis en GA4

| Dato | Qué significa y dónde consultarlo |
| --- | --- |
| Actividad reciente | **Informes → Tiempo real**: usuarios de los últimos 5 y 30 minutos, con desglose por minuto. |
| Actividad por hora | En **Explorar**, usa Fecha + hora como dimensión y Usuarios activos como métrica. |
| Usuarios del día | Visitantes medidos en el periodo seleccionado; comprueba si el informe muestra usuarios activos o totales. |
| Sesiones | Visitas o periodos de actividad. Una misma persona puede iniciar varias. |
| Páginas vistas | Visualizaciones de la agenda, fichas y Mi agenda; una visita puede producir varias. |
| Procedencia | Fuentes y medios de adquisición, como búsqueda, redes, campañas etiquetadas o acceso directo. |
| Contenido consultado | Páginas que reciben más visualizaciones. |

**“30 usuarios en los últimos 5 minutos” no significa 30 personas conectadas en
este segundo.** Puede incluir visitantes que ya cerraron la página. GA4 mide
actividad reciente; no mantiene una lista de todas las conexiones abiertas.

Los datos de tiempo real suelen estar disponibles en unos minutos. Los informes
normales de una propiedad estándar pueden tener 2–6 horas de retraso, y los datos
pueden terminar de procesarse en 24–48 horas. Para vigilar una publicación ahora,
usa Tiempo real; para comparar franjas horarias, usa el informe por hora cuando
los datos se hayan procesado.

Las mediciones son estimaciones: distintos dispositivos, restricciones del
navegador y bloqueadores pueden cambiar lo que se cuenta. Tampoco conviene sumar
usuarios de varias horas para deducir personas únicas del día: alguien puede
aparecer en varias franjas.

Referencias: [Tiempo real](https://support.google.com/analytics/answer/9271392?hl=es),
[frescura de datos](https://support.google.com/analytics/answer/11198161?hl=es),
[dimensión dateHour](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema#dateHour).

## 7. Preparar el informe por hora

1. Abre **Explorar → Exploración libre**.
2. Selecciona un periodo ya procesado, por ejemplo ayer.
3. Añade la dimensión **Fecha + hora** (`dateHour`) y, si prefieres una comparación
   de horas del día, **Hora**.
4. Añade la métrica **Usuarios activos**. Puedes añadir también Sesiones y Vistas.
5. Pon Fecha + hora en las filas y las métricas en los valores.
6. Guarda la exploración como **Venti · usuarios por hora**.

Esa vista es histórica por franja horaria; no promete una actualización definitiva
cada hora. Para actividad recién ocurrida, abre el informe separado de Tiempo real.

## 8. Actualizar eventos cada día o cada dos días

Si quieres buscar y revisar fuentes antes de preparar la publicación:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_publicacion.sh --actualizar
```

Si ya actualizaste PostgreSQL y solo quieres preparar los archivos:

```bash
./scripts/preparar_publicacion.sh
```

Sube **el nuevo `dist.zip`** al proyecto existente. Los archivos privados también
se regeneran. El sitio de internet muestra la última versión que publicaste;
actualizar tu base local por sí solo no cambia Cloudflare.

Los visitantes conservan sus guardados entre publicaciones si siguen usando la
misma dirección y navegador. No tienen que iniciar sesión. Cambiar de subdominio
o borrar el almacenamiento del navegador separa o elimina esa agenda local.

## 9. Vista previa del paquete y directorio privado

Para revisar solo lo que se publicará, abre otra terminal:

```bash
cd /home/gustarting/venti/peru_eventos
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist
```

Visita `http://localhost:8080/`. Para filtros y guardados usa HTTP; abrir
`index.html` con doble clic no equivale a servir el sitio.

El directorio de comunidades se abre por separado desde el Explorador de Windows,
entrando en `private` y abriendo `comunidades.html` o `comunidades.md`. No lo copies
a `dist`. La exportación normal siempre lo mantiene fuera.

## 10. Capacidad y costos

La arquitectura sirve archivos por CDN y resuelve filtros y guardados en cada
navegador. Los visitantes no consultan tu PostgreSQL. Esto evita contratar un VPS
solo para servir la agenda. Cloudflare documenta solicitudes estáticas gratuitas
y sin límite de cantidad; las funciones de servidor tienen cuotas distintas y
este paquete no las utiliza. El plan gratuito de Pages admite 500 compilaciones
mensuales.

100–300 personas mirando a la vez y un pico de 800 no equivalen a 800 peticiones
por segundo. El consumo también depende de las visitas del día, las imágenes y
las recargas. No se ha medido una prueba de carga de 800 navegadores reales; la
elección de CDN reduce el trabajo que debe hacer tu infraestructura.

Referencias: [precios de Pages](https://developers.cloudflare.com/pages/functions/pricing/),
[límites de Pages](https://developers.cloudflare.com/pages/platform/limits/).
