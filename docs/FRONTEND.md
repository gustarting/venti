# Renovación del frontend · 15 de octubre de 2026

Actualización posterior: la agenda muestra todos los resultados sin paginación, con tarjetas compactas y acceso directo a inscripción. El comportamiento y la verificación actuales están en [Luma y tarjetas](LUMA_Y_TARJETAS.md). Las cifras y pruebas siguientes describen la versión del 15 de octubre.

Se trabajó sobre la aplicación real en `/home/gustarting/venti/peru_eventos`.
Frontend: plantillas Django en `templates/`, estilos `static/app.css`, mejora
progresiva `static/app.js` y SVG locales. PostgreSQL y las rutas existentes se
conservan. No hubo despliegue público; la vista previa local usa el puerto 8000.

## Cambios

- Paleta oscura carbón/salvia con menos neón, elegida explícitamente por el usuario.
- Tipografía más legible, botones consistentes, foco visible e iconos SVG.
- Ciudad y fecha junto al buscador; temas, precio, modalidad y otros filtros bajo
  un desplegable nativo. Aplicación explícita, sin recargar al cambiar un select.
- Accesos rápidos a la semana, entrada gratuita, virtuales y hackathons.
- Filtros activos removibles individualmente. Los enlaces conservan el resto de
  parámetros, incluido un conjunto de temas. La paginación reinicia al filtrar.
- Búsqueda por varias palabras, sin distinguir tildes ni mayúsculas, incluyendo
  nombre, organizador, descripción, comunidad, ciudad y temas.
- Tarjetas con fecha, precio, lugar, temas y evidencia; 24 por página. Fuentes,
  fichas, cuentas y agenda guardada comparten el sistema visual.
- Imágenes opcionales con recuperación ante errores. El detalle conserva el
  cartel completo; las tarjetas usan un encuadre uniforme. Las fechas y las
  imágenes no se inventan para llenar espacios.

## Imágenes

44 de los 80 eventos próximos tienen imagen verificada en los metadatos de su
convocatoria: 37 URLs distintas. No se asignó una portada genérica de calendario
a todos sus eventos. El snapshot reproducible es `data/event_images.json`.

17 imágenes únicas pudieron prepararse como WebP locales a tamaños acotados:
los originales sumaron **2.061.436 bytes** y las miniaturas **210.160 bytes**
(89,8 % menos). Los originales no se amplían. Las imágenes de Luma usan las
transformaciones de su propio CDN con anchos de hasta 480/960 px y `srcset`.
Las demás conservan su URL original si el servidor no permite su descarga.

La migración `0005` añade `Event.image_url`, editable en el administrador y
alimentado por los extractores JSON-LD, Bevy y Crafter. La página de un visitante
no rastrea fuentes ni descarga imágenes desde Python. Los comandos de imágenes
se ejecutan fuera de la solicitud HTTP; sus límites y uso están en el README.

## Comprobaciones realizadas

- Suite completa de **57 pruebas**: correcta. Después de añadir compresión,
  se repitieron las **13 pruebas del frontend**, incluida la nueva de gzip:
  correctas (58 pruebas diferentes en total).
- `manage.py check`: correcto; `makemigrations --check --dry-run`: sin cambios.
- `collectstatic` en modo producción: correcto, con archivos versionados y
  comprimidos por WhiteNoise. `node --check static/app.js`: correcto.
- Chromium: escritorio 1440 px; móvil 390 y 320 px; tableta 768 px.
- Búsqueda, combinación y eliminación de filtros, agrupación mes/semana/día,
  paginación, estado vacío, detalle con imagen y descarga ICS: correctos.
- Búsqueda y desplegable de filtros con JavaScript desactivado: correctos.
- Sin errores JavaScript ni desbordamientos horizontales en las vistas revisadas.
- Contraste de texto calculado sobre fondos renderizados de agenda y comunidades:
  sin fallos detectados; mínimo observado en la agenda **6,53:1**.
- Impeccable 4.5.2 instalado localmente, contexto ejecutado y detector manual sin
  hallazgos. El detector no resuelve `{% static %}` dentro del HTML de Django;
  por eso se verificaron colores e interacción en el navegador. No se activaron
  hooks ni se atribuye al detector una auditoría completa.

## Mediciones locales

Chromium headless, sin ralentización de red ni CPU, una muestra por viewport.
El antes y el después incluyen contenido distinto: ahora hay imágenes y otros
controles. Estos datos son observaciones locales, no percentiles de usuarios,
ni puntuaciones Lighthouse, ni una medición de INP.

| Medida | Antes | Después |
| --- | ---: | ---: |
| LCP, escritorio | 544 ms | 476 ms |
| LCP, móvil 390 px | 368 ms | 308 ms |
| CLS observado | 0 | 0 |
| HTML inicial transferido, escritorio | 55.403 bytes, sin gzip | 8.334 bytes, con gzip |
| HTML decodificado, escritorio | 55.403 bytes | 84.544 bytes |
| TTFB, escritorio | 173 ms | 236 ms |

La transferencia HTML disminuye por compresión aunque el contenido decodificado
crece por las imágenes responsivas y los SVG. El TTFB de esa muestra aumentó;
no se concluye que el servidor sea más rápido. El JS propio pesa 1.622 bytes
(695 bytes con gzip); CSS e iconos suman aproximadamente 6,7 KB con gzip. El
servidor de desarrollo sirve los estáticos sin la compresión de producción.

Antes de afirmar objetivos de Core Web Vitals de producción, faltan mediciones
con dispositivos y conexiones reales. Los recursos de fuentes externas pueden
cambiar o dejar de estar disponibles: el diseño conserva la información legible.

## Evidencia

- [Escritorio](frontend-desktop.png), [móvil](frontend-mobile.png),
  [tarjetas](frontend-events.png), [tarjetas en móvil](frontend-events-mobile.png).
- JSON: `frontend-baseline.json`, `frontend-review.json`, `frontend-confirm.json`.
- Copia previa de plantillas, estilos y lógica: `.runtime/frontend-before/`.
- Preferencias y reglas: `PRODUCT.md` y `DESIGN.md`.

## Referencias de diseño y optimización

- [Impeccable](https://impeccable.style/).
- [Color de Jakub Krehel](https://github.com/jakubkrehel/skills/tree/main/skills/better-colors).
- [Tipografía de Jakub Krehel](https://github.com/jakubkrehel/skills/tree/main/skills/better-typography).
- [Transformación de imágenes en Cloudflare](https://developers.cloudflare.com/images/optimization/features/).
- [Miniaturas en Pillow](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.thumbnail).
