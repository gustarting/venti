# Diagnóstico y corrección del 6 de noviembre de 2026

El arranque de la captura terminó correctamente: PostgreSQL inició, las migraciones estaban aplicadas y Django escuchaba en el puerto 8000. `0 eventos nuevos` en una importación indica que esos registros ya estaban guardados. El aviso sobre el servidor de desarrollo es normal en localhost.

## Problemas comprobados

1. DuckDuckGo accedía al primer enlace de un bloque HTML sin verificar que existiera. Un bloque mal formado provocaba `IndexError` y hacía perder los resultados de toda la respuesta.
2. La reserva de motores solo admitía disponibilidad inmediata. Después de usar tres motores podía terminar la tanda milisegundos antes de que un motor sano terminara su pausa. El límite 24 era un máximo; no se ejecutaban 24 consultas.
3. Bing devolvió resultados irrelevantes incluso para una consulta específica de WE. Una respuesta HTTP 200 no garantiza relevancia. Esos resultados deben descartarse, no publicarse para aumentar un contador.
4. El navegador de Scrapling 0.4 esperaba `load` incluso cuando había contenido legible. Las páginas con recursos lentos podían agotar 25 segundos. El HTML y los datos estructurados siguen siendo la primera opción.
5. El comando usado en la captura buscaba y procesaba candidatos, pero no actualizaba las agendas registradas que ya daban acceso directo a convocatorias.
6. SearXNG emitía el aviso de encabezados de proxy porque la instancia WSL se consulta directamente, sin proxy. No era la causa del `IndexError` ni un error de Django.

## Solución aplicada

- Reserva de un turno cercano para motores sanos; se conserva la pausa compartida y la espera por errores, CAPTCHA y HTTP 429.
- Parche revisado para la versión fijada de SearXNG: retener bloques válidos, admitir el enlace de resultado fuera de `h2` y comunicar error si todos los bloques son ilegibles. `search.sh` lo aplica una sola vez y detecta cambios incompatibles de versión.
- Lanzador privado en `127.0.0.1:8888` que deriva `X-Real-IP` de `REMOTE_ADDR` y elimina direcciones reenviadas proporcionadas por el cliente.
- Navegación controlada hasta `DOMContentLoaded`, con espera corta para JavaScript. Se conservan las comprobaciones de hosts, robots, direcciones privadas, límites de páginas, bytes, solicitudes y métodos de solo lectura. Scrapling sigue extrayendo texto y enlaces. PDF/PaddleOCR siguen como alternativas posteriores.
- El comando `discover_sources` también actualiza agendas, salvo una revisión concreta con `--url` o `--sources 0`. `refresh_events` sigue siendo la entrada habitual.
- La validación revisa primero las pistas encontradas en la búsqueda actual. Después utiliza el presupuesto restante en la cola anterior. Esta preferencia conserva las concesiones, esperas y comprobaciones de cada enlace.
- Vocabulario ampliado para reconocer Power Apps, Power Automate, low-code, no-code y SAP/ERP como temas tecnológicos. El catálogo presencial de WE descubre sus fichas sin confundir una página con varios grupos con un único evento.

## Cursos de WE Educación

Se revisaron las tres páginas originales, el catálogo presencial, la información de contacto y la configuración pública de grupos y tarifas del HTML. El índice del buscador contenía horarios antiguos: la página actual de SAP mostraba 22 de noviembre, y Power Apps/Automate 09:00–13:00.

Se incorporaron tres cursos con siete grupos: Power BI (7 de noviembre de 2026 y 9 de enero de 2027), SAP HANA Integral (22 de noviembre de 2026, 10 de enero y 21 de febrero de 2027) y Power Apps/Automate (7 de noviembre de 2026 y 9 de enero de 2027).

**Todos esos inicios son tentativos**: WE muestra día y mes en Inicio; el año se obtiene únicamente del calendario de cuotas del mismo grupo, con vencimiento posterior cercano y coincidencia del día de la semana. Si faltan esas comprobaciones no se genera una fecha. No se elige el año actual automáticamente. La inferencia y sus valores originales se conservan en la evidencia y se explican al visitante.

La fecha de la última sesión y el cierre de inscripción permanecen vacíos. El horario es el de las sesiones; no se afirma que el curso funcione continuamente. Se distinguen las tarifas generales al contado (S/ 436, S/ 531 y S/ 423), las estudiantiles y los totales en cuotas. La cuota inicial de S/ 150 no se presenta como precio total. Son precios publicados en el momento de la consulta, sujetos a vigencia del proveedor.

`data/discovery_research.json` conserva la comunidad, las cuatro fuentes, los siete grupos y sus evidencias. El adaptador permite detectar futuros grupos en esas páginas sin añadirlos manualmente a la interfaz. No se enviaron formularios de inscripción, compras ni mensajes.

## Validación y uso

```bash
cd /home/gustarting/venti/peru_eventos
.venv/bin/python manage.py refresh_events
```

Si el buscador no está disponible:

```bash
.venv/bin/python manage.py refresh_events --searches 0
```

Respaldo, inventario previo, informe real y capturas: `.runtime/discovery-followup/`. Repetir la importación de WE creó cero registros adicionales. La suite de Django pasó con 135 pruebas; el parser de DuckDuckGo y el lanzador local tienen seis pruebas adicionales en `scripts/test_searxng_local.py`.

La ejecución real revisó cuatro agendas (dos eventos actualizados), completó seis consultas sin errores de motores y encontró 27 enlaces nuevos. La revisión posterior de ocho pistas de esa tanda encontró anuncios pasados y una página con HTTP 403; no se publicaron como futuros. Los siete grupos de WE se incorporaron mediante consulta y extracción de las páginas originales. `browser-report.json` confirma los siete grupos en móvil y escritorio, sin desbordamiento ni errores JavaScript.

Referencias: [parser original de DuckDuckGo](https://github.com/searxng/searxng/blob/cccbc9e158b0ac3bb2158e9841a647a5bec57b57/searx/engines/duckduckgo.py), [API SearXNG](https://docs.searxng.org/dev/search_api.html), [direcciones y proxies en SearXNG](https://docs.searxng.org/src/searx.botdetection.html), [estados de navegación en Playwright](https://playwright.dev/python/docs/api/class-page#page-goto-option-wait-until), [WE presencial](https://www.we-educacion.com/cursos-presenciales).
