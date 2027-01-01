# Seguridad de Venti

## Comunicar un problema

Se mantiene la versión de `main`. Usa [Report a vulnerability](https://github.com/gustarting/venti/security/advisories/new) para contactar en privado. Si GitHub no muestra esa opción, pide al responsable del repositorio que habilite los informes privados sin publicar los detalles del problema.

Incluye la revisión afectada, el componente, el impacto y un ejemplo con datos ficticios. Evita publicar secretos, correos, capturas de la administración y registros completos en incidencias o propuestas de cambios. Si una credencial se ha expuesto, su propietario debe revocarla o rotarla de inmediato y revisar su uso.

## Antes de enviar cambios

- Mantén fuera de Git la base editorial, las cuentas, el directorio privado, la investigación, las copias de seguridad y los archivos de entorno. Los únicos archivos admitidos en `data/` son `public_events.json`, `public_site.json` y `event_image_assets.json`.
- Selecciona los archivos por nombre. Revisa `git diff --cached`, incluidas las descripciones de eventos, las notas, los enlaces y las imágenes. Los datos que entran en un commit pueden seguir visibles en el historial aunque luego se borren.
- Ejecuta `python3 scripts/verificar_github.py` para revisar el índice. En Linux x86-64 o WSL ejecuta también `bash scripts/verificar_secretos.sh`. Este segundo control descarga Gitleaks, verifica su SHA-256 y analiza localmente el historial de la rama y los cambios preparados. En otras plataformas usa [Gitleaks](https://github.com/gitleaks/gitleaks) con `git --redact=100 --log-opts=HEAD` y `git --redact=100 --pre-commit --staged`.
- Detén la publicación si hay alertas. Los controles automáticos no pueden determinar si tienes autorización para compartir un dato o una imagen.
- Ejecuta `bash scripts/verificar_flujos.sh` en Linux x86-64. El script descarga versiones fijadas de [actionlint](https://github.com/rhysd/actionlint) y [zizmor](https://github.com/zizmorcore/zizmor), verifica sus archivos y analiza los flujos en local.

## Catálogo y navegador

La versión 2 de `eventos.json` entrega datos de presentación en `display`. Las tarjetas se crean clonando la plantilla local. Mantén los textos externos como texto, valida las URL antes de enlazarlas y evita interpretar HTML del catálogo. La [guía de OWASP sobre el DOM](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html) explica por qué.

Las vistas de ficha y calendario admiten eventos publicados y redirecciones a fichas públicas. Las imágenes de la exportación se limitan a los dominios incluidos en el catálogo y a los recursos locales. Si incorporas un recurso estático, revisa `public_assets()` en `events/services/static_site.py`. Las miniaturas deben figurar en el manifiesto aprobado.

Comprueba el archivo `_headers` generado y la respuesta HTTPS después de cada despliegue. Las [reglas de Pages](https://developers.cloudflare.com/pages/configuration/headers/) se aplican a los archivos estáticos. Los controles de Django cubren el servidor de desarrollo por separado.

## Despliegues

El flujo fija las acciones por commit y la imagen de PostgreSQL por digest. Las ruedas de Python de `requirements-public.txt` corresponden a CPython 3.12 en Linux x86-64. Para actualizarlas verifica que la versión y el SHA-256 coincidan con el archivo publicado en PyPI y ejecuta la instalación con [verificación de hashes de pip](https://pip.pypa.io/en/stable/topics/secure-installs/). Revisa periódicamente los identificadores fijados de las herramientas y los contenedores.

El flujo usa un PostgreSQL temporal y permisos de lectura en GitHub. La construcción funciona sin secretos de Cloudflare. Solo el trabajo de publicación de `gustarting/venti` en `main` usa el entorno `production`. Limita ese entorno a la rama `main` y guarda allí las credenciales de Pages. En la cuenta de Cloudflare limita el token a la cuenta necesaria y al permiso **Cloudflare Pages · Edit**.

Revisa con especial cuidado los cambios en `.github/`, `scripts/`, las dependencias y el código que genera el sitio. No ejecutes cambios externos con secretos, con acceso al entorno editorial ni con un runner propio conectado a tu red.
