# Ampliación de fuentes de Venti · 4 de noviembre de 2026

Se amplió la investigación y el backend de extracción sobre la base PostgreSQL existente. Las plantillas, CSS, JavaScript, vistas y rutas públicas se conservaron. El respaldo previo está en `.runtime/discovery-upgrade/before.dump`; no debe distribuirse junto al código.

## Datos incorporados

- 17 eventos nuevos revisados en sus páginas oficiales: 218 eventos en total, 105 próximos al 04/11/2026, frente a 201 y 88 antes de esta ampliación.
- 20 comunidades nuevas y 29 perfiles enriquecidos en total; el directorio pasa de 251 a 271 comunidades.
- 57 fuentes nuevas: de 420 a 477. El archivo reproducible incluye 63 fuentes entre nuevas y revisadas.
- 60 relaciones revisadas con evidencia literal y URL: canales sociales, universidades, organizadores, aliados y sedes. Las relaciones adicionales extraídas de JSON-LD se guardan por separado con el campo que las acredita.
- 640 enlaces candidatos únicos y 1.480 consultas bilingües preparadas al terminar la verificación. Los enlaces encontrados en búsqueda son candidatos. No cuentan como eventos confirmados. La primera ejecución real de SearXNG hizo 12 consultas, obtuvo 117 resultados y no tuvo errores de API; cuatro páginas candidatas revisadas aún no justificaron nuevos eventos.

Los campos no publicados permanecen vacíos o desconocidos. Los talleres UNSA separan estudiantes y docentes, exigen pertenencia a UNSA y correo institucional. La UPAO anunció ediciones virtuales para Trujillo y Chimbote: se conservan como convocatorias distintas aunque compartan formulario. El precio genérico de ESAN CIE no se atribuye a cursos específicos. La oferta de pronto pago de Quick Learning no se convierte en cierre de inscripción.

La lista completa, los textos originales, las fechas de consulta, las redes y las evidencias están en [`data/discovery_research.json`](../data/discovery_research.json). Su importación es idempotente y conserva los eventos existentes.

## Convocatorias nuevas

| Convocatoria oficial | Inicio publicado | Ciudad / modalidad |
| --- | --- | --- |
| [Growth Marketing con IA para potenciar negocios digitales](<https://www.esan.edu.pe/cie/growth-marketing-con-ia-para-potenciar-negocios-digitales?ciudad=online&modalidad=online>) | 2026-11-11 | Virtual |
| [Agentes de IA para Marketing: Automatización y Optimización en la Era Digital](<https://www.esan.edu.pe/cie/agentes-de-ia-para-marketing?ciudad=online&modalidad=online>) | 2026-11-17 | Virtual |
| [Visual Analytics: del dato a la pregunta y al gráfico adecuado](<https://www.esan.edu.pe/quick-learning/visual-analytics-del-dato-a-la-pregunta-y-al-grafico-adecuado>) | 2026-11-09 | Virtual |
| [Herramientas de IA para gestionar la innovación y colaboración](<https://www.esan.edu.pe/quick-learning/herramientas-de-ia-para-gestionar-la-innovacion-y-colaboracion?ciudad=online&modalidad=online>) | 2026-11-23 | Virtual |
| [Gemini Academy UNSA: jornada presencial para estudiantes](<https://www.unsa.edu.pe/geminiacademy/>) | 2026-11-12 | Arequipa · Presencial |
| [Gemini Academy UNSA: jornada presencial para docentes](<https://www.unsa.edu.pe/geminiacademy/>) | 2026-11-13 | Arequipa · Presencial |
| [Congreso Internacional UPC 2026: Inteligencia Artificial, Ciberseguridad y Ciencia de Datos](<https://noticias.upc.edu.pe/2026/09/23/upc-impulsa-el-congreso-internacional-2026-sobre-inteligencia-artificial-ciberseguridad-y-ciencia-de-datos/>) | 2026-11-24 | Lima · Presencial |
| [Gestión de Riesgos de TI y Ciberseguridad · UPN](<https://www.upn.edu.pe/posgrado/cursos/gestion-de-riesgos-de-ti-y-ciberseguridad>) | 2026-11-17 | Virtual |
| [Diplomado en Comunicación y Marketing Digital · UPN](<https://www.upn.edu.pe/posgrado/diplomados/comunicacion-y-marketing-digital>) | 2026-11-28 | Virtual |
| [Edición de Videos con Adobe Premiere Pro CC · INFOPUCP](<https://educacioncontinua.pucp.edu.pe/cursos/edicion-videos-adobe-premiere-pro-cc/>) | 2026-11-08 | Lima · Presencial |
| [Diplomatura en Gestión Ágil de la Innovación · CIDE PUCP](<https://emprende.pucp.edu.pe/diplomatura/gestion-agil-innovacion/>) | 2027-01-14 | Virtual |
| [Conversatorio: Uso de la inteligencia artificial en la investigación · UCSP](<https://ucsp.edu.pe/agenda/semana-de-investigacion/?tab=presentacion>) | 2026-11-11 | Arequipa · Presencial |
| [Integración del diseño gráfico en la producción audiovisual · IPAD](<https://www.ipad.edu.pe/portal/evento-integracion-del-diseno-grafico-en-la-produccion-audiovisual>) | 2026-11-07 | Lima · Presencial |
| [NASA Space Apps Challenge 2026 · Trujillo (UPAO)](<https://upao.edu.pe/noticia/UPAO-sera-anfitriona-del-NASA-Space-Apps-Challenge-Trujillo-Chimbote/>) | 2026-11-14 | Trujillo · Virtual |
| [NASA Space Apps Challenge 2026 · Chimbote (UPAO)](<https://upao.edu.pe/noticia/UPAO-sera-anfitriona-del-NASA-Space-Apps-Challenge-Trujillo-Chimbote/>) | 2026-11-14 | Chimbote · Virtual |
| [Kirothon - Primer Día](<https://www.meetup.com/aws-user-group-chiclayo/events/317155091/>) | 2026-12-11 | Chiclayo · Presencial |
| [Meetup #7 (Presencial) - ¡Nos vemos en NASA Space Apps Piura!](<https://www.meetup.com/aws-user-group-piura/events/317016939/>) | 2026-11-14 | Piura · Presencial |

## Comunidades y unidades académicas

Los perfiles incorporan nombre, ciudad o cobertura publicada, web, temas, redes y universidades vinculadas. Las listas JSON de redes y universidades contienen su propia evidencia; una lista vacía significa que no se verificó ese dato. Se añadieron capítulos regionales y estudiantiles, el Laboratorio I+D de Python Lima, las incubadoras JAKU y Kaman y unidades de distintas universidades. Las relaciones de ponentes con sus empleadores no se clasifican como patrocinio.

| Perfil revisado | Página consultada |
| --- | --- |
| Python Lima Perú | [Fuente oficial](<https://www.pylimaperu.org/contacto>) |
| Laboratorio I+D de Python Lima | [Fuente oficial](<https://www.pylimaperu.org/laboratorio>) |
| GDG Cloud Lima | [Fuente oficial](<https://gdg.community.dev/gdg-cloud-lima/>) |
| ACM UTEC | [Fuente oficial](<https://utec.acm.org/>) |
| Pontificia Universidad Católica del Perú | [Fuente oficial](<https://www.pucp.edu.pe/noticias-y-eventos/>) |
| OWASP Lima | [Fuente oficial](<https://owasp.org/chapters/lima>) |
| AWS Community Day Perú | [Fuente oficial](<https://awscommunityday.pe/>) |
| AWS User Group Perú | [Fuente oficial](<https://awsugperu.cloud/>) |
| AWS User Group Arequipa | [Fuente oficial](<https://www.meetup.com/es-es/aws-user-group-arequipa/>) |
| AWS User Group Chiclayo | [Fuente oficial](<https://www.meetup.com/aws-user-group-chiclayo/>) |
| AWS User Group Piura | [Fuente oficial](<https://www.meetup.com/aws-user-group-piura/>) |
| AWS User Group Tacna | [Fuente oficial](<https://www.meetup.com/aws-user-group-tacna/>) |
| AWS SBG at UNTELS | [Fuente oficial](<https://www.meetup.com/aws-cloud-club-at-untels/>) |
| AWS SBG at UNSA (Peru) | [Fuente oficial](<https://www.meetup.com/es/aws-cloud-club-in-peru/>) |
| JAKU Emprende UNSA | [Fuente oficial](<https://vri.unsa.edu.pe/oficina-de-desarrollo-de-incubadoras-de-empresas-servicios/>) |
| Incubadora de Negocios Kaman | [Fuente oficial](<https://ucsp.edu.pe/kaman/presentacion/>) |
| CSH UTEC | [Fuente oficial](<https://csh.org.pe/>) |
| ESAN · Educación Ejecutiva | [Fuente oficial](<https://www.esan.edu.pe/cie>) |
| UNSA · Oficina de Tecnologías de la Información | [Fuente oficial](<https://www.unsa.edu.pe/geminiacademy/>) |
| UPC · Carreras de Ciberseguridad y Sistemas | [Fuente oficial](<https://noticias.upc.edu.pe/2026/09/23/upc-impulsa-el-congreso-internacional-2026-sobre-inteligencia-artificial-ciberseguridad-y-ciencia-de-datos/>) |
| UPN · Escuela de Posgrado | [Fuente oficial](<https://www.upn.edu.pe/posgrado/cursos/gestion-de-riesgos-de-ti-y-ciberseguridad>) |
| INFOPUCP | [Fuente oficial](<https://educacioncontinua.pucp.edu.pe/cursos/edicion-videos-adobe-premiere-pro-cc/>) |
| CIDE PUCP | [Fuente oficial](<https://emprende.pucp.edu.pe/diplomatura/gestion-agil-innovacion/>) |
| UCSP · Dirección de Investigación | [Fuente oficial](<https://ucsp.edu.pe/agenda/semana-de-investigacion/?tab=presentacion>) |
| IPAD · Instituto Peruano de Arte y Diseño | [Fuente oficial](<https://www.ipad.edu.pe/portal/evento-integracion-del-diseno-grafico-en-la-produccion-audiovisual>) |
| UPAO · NASA Space Apps Trujillo y Chimbote | [Fuente oficial](<https://upao.edu.pe/noticia/UPAO-sera-anfitriona-del-NASA-Space-Apps-Challenge-Trujillo-Chimbote/>) |
| UNMSM · Facultad de Psicología | [Fuente oficial](<https://psicologia.unmsm.edu.pe/paginas/noticias/docencia-con-ia.php>) |
| UNAP Puno · Escuela de Posgrado | [Fuente oficial](<https://curso.epg-unap.edu.pe/>) |
| UCSM · Jornada Internacional de Ingeniería de Sistemas | [Fuente oficial](<https://jinis.ucsm.edu.pe/jinis/index.php>) |

## Funcionamiento

1. **SearXNG** ejecuta consultas pequeñas por las ocho familias bilingües solicitadas, señales de evento y ciudades peruanas. También busca por nombre de comunidad sin exigir Perú, y por facultades, capítulos estudiantiles, laboratorios e incubadoras. `SearchQuery` registra intentos y rota las consultas; `DiscoveredLink` conserva cada enlace con sus evidencias.
2. **Scrapling** descubre enlaces y lee HTML. Se priorizan JSON-LD y adaptadores existentes; después se buscan fechas explícitas en HTML. Las páginas que requieren JavaScript pueden pasar a Chromium. Toda petición HTTP del navegador usa el mismo control de dominios, robots, TLS, tamaño y frecuencia que el rastreador. Se limitan páginas, solicitudes y documentos por fuente.
3. **PaddleOCR** lee imágenes y páginas de PDF escaneadas en CPU; los PDF con texto se leen primero con pypdf. Se conservan texto, método y evidencias. La extracción exige fecha con año; un OCR sin fecha suficiente queda para revisión.
4. El **LLM local opcional** recibe contenido ambiguo por la API de Ollama y devuelve anotaciones con citas literales comprobables. Sus propuestas no publican eventos automáticamente. No se configuró ni probó un modelo en esta instalación.
5. **PostgreSQL** guarda perfiles, fuentes, candidatos, relaciones, capturas y revisiones. Se distinguen publicación, inicio del evento y cierre de inscripción. Se conservan público permitido, modalidad, sede y precio solo cuando la fuente los respalda.
6. La ingestión identifica anuncios compartidos por título/fecha/ciudad y enlaces oficiales normalizados, conservando varias evidencias. Las agendas compartidas y ediciones regionales no se fusionan indiscriminadamente. Cambios de fecha, cancelación, inscripción o precio generan `EventRevision`; una fecha nueva sin hora publicada suspende los recordatorios pendientes hasta conocer esa hora.

## Ejecución local

La base existente y los 17 eventos ya están actualizados. Para una instalación nueva o para reproducir la carga:

```bash
cd /home/gustarting/venti/peru_eventos
uv sync --frozen --extra ocr
.venv/bin/python manage.py migrate
.venv/bin/python manage.py import_enrichment
```

En `.env`, `DISCOVERY_BROWSER_ENABLED=1` y `DISCOVERY_OCR_ENABLED=1` habilitan las etapas correspondientes. La primera ejecución de PaddleOCR descarga sus modelos oficiales a `.runtime/paddle/`.

Para instalar el navegador en otra copia:

```bash
PLAYWRIGHT_BROWSERS_PATH="$PWD/.runtime/browsers" .venv/bin/playwright install chromium
```

Esta copia utiliza un Chromium ya instalado mediante `DISCOVERY_BROWSER_EXECUTABLE` en `.env`. Ese ajuste permite reutilizar una instalación local; en Docker se vacía y se usa el navegador instalado en la imagen. No hace falta descargar otro Chromium para continuar en esta copia.

En una terminal, iniciar SearXNG y mantenerlo abierto:

```bash
./scripts/search.sh
```

El script usa la revisión fijada en `searxng/REVISION`, un entorno Python separado y una configuración local con secreto generado. Si SearXNG ya está disponible en el puerto 8888, lo informa y termina. No necesita reemplazar la base existente.

En otra terminal:

```bash
.venv/bin/python manage.py refresh_events
.venv/bin/python manage.py crawl_sources --workers 3 --pages 4
```

`discover_sources --seed-only` prepara las consultas sin buscar. `--family` permite limitarse a una familia (por ejemplo `ai_data`, `security_governance` o `automation`). El rastreador conserva los adaptadores previos y recorre páginas vinculadas dentro del presupuesto configurado.

Compose añade el servicio SearXNG; requiere `SEARXNG_SECRET` en `.env`. El worker y un único Beat ejecutan búsqueda y rastreo cada 48 horas. La sesión comprobó Django/PostgreSQL/SearXNG directamente en WSL; Docker y el funcionamiento permanente de Redis/Celery no se ejecutaron aquí. Mantener solo `runserver` no activa las tareas periódicas.

## Errores del registro de terminal

| Situación | Tratamiento |
| --- | --- |
| `empty` | La consulta no obtuvo un evento publicable; se conservan enlaces, texto y razón. No equivale a comunidad inactiva. |
| HTTP 404 / 410 | Se conserva la fuente histórica y se programa reintento a 30 días. El antiguo sitio CSH de GitHub se deshabilitó y se incorporaron sus sitios actuales verificados. |
| HTTP 403 / 429 | Se registra el bloqueo, se respeta `Retry-After` y se aplica espera progresiva. No se eluden bloqueos. |
| Certificado TLS inválido | Se registra el problema y se reintenta después de siete días. No se usa `verify=False`. |
| Dominio fuera de lista | Se admiten alias www y la migración lu.ma/luma.com. Otros hosts requieren evidencia de vínculo o configuración explícita de esa fuente. |
| Calendarios globales de Meetup | No se recorren como si pertenecieran a un grupo local; se exige el mismo grupo para sus eventos y relaciones. |
| Navegador o OCR no disponibles | Se conserva la extracción previa y el error de la etapa; no se inventan datos para completar el evento. |

Para comprobar una fuente concreta antes de que venza su espera: `.venv/bin/python manage.py crawl_sources --source ID --pages 2 --force`. `--force` solo adelanta el intento; mantiene las restricciones de acceso.

## Pendientes de confirmar

- [JINIS 2026](<https://jinis.ucsm.edu.pe/jinis/index.php>): El índice del buscador anuncia 11–13 de noviembre de 2026; la página original devuelve 403. Revalidar antes de publicar.
- [Docencia con IA: estrategias éticas para diseñar y evaluar](<https://psicologia.unmsm.edu.pe/paginas/noticias/docencia-con-ia.php>): Publicación del 2/11/2026. El cronograma dice 4, 5 y 9 de noviembre sin año en esas líneas. Restringido a docentes ordinarios UNMSM; revisar documento vinculado.
- [Python aplicada a investigación, políticas públicas e IA](<https://curso.epg-unap.edu.pe/>): El portal dice 11 de noviembre, de 19:00 a 22:00; falta año explícito en esa convocatoria.
- [ACM UTEC · calendario 2026-2](<https://utec.acm.org/calendario>): Enlazado por la página oficial; responde 404. No se asume que el capítulo esté inactivo.
- [Facultad de Ingeniería Industrial UNMSM · anuncio de IA y datos](<https://industrial.unmsm.edu.pe/%F0%9F%87%B5%F0%9F%87%AA%F0%9F%A4%9D%F0%9F%87%AF%F0%9F%87%B5-san-marcos-conecta-con-japon-a-traves-de-la-inteligencia-artificial/>): Enlace proporcionado como punto de partida. La consulta directa falla al verificar el certificado TLS; queda pendiente de validar fecha, participantes y relaciones. No se desactiva la verificación del certificado.

## Verificación

- 89 pruebas Django aprobadas, incluido renderizado real con Chromium, deduplicación entre fuentes, reprogramaciones, cancelaciones y relaciones. Resultados registrados en `.runtime/discovery-upgrade/final-tests.log`.
- SearXNG: respuesta JSON real, consultas guardadas y candidatos persistidos.
- Scrapling/Chromium: renderizado JavaScript, solicitud de datos interceptada y consulta a PostgreSQL desde el hilo de extracción comprobados.
- PaddleOCR: lectura real de una imagen con título, fecha, ciudad e inscripción; modelos instalados en la caché local.
- Importación repetida: cero eventos, comunidades o fuentes duplicados.
- Migraciones sin cambios pendientes y `manage.py check` sin incidencias.
- Los IDs de las 251 comunidades, 420 fuentes y 201 eventos originales siguen presentes. Los 90 archivos de interfaz y rutas/vistas comprobados tienen el mismo SHA-256 anterior a esta ampliación.

El informe mecánico de la comprobación está en `.runtime/discovery-upgrade/audit.json`. Los resultados de buscadores y las páginas bloqueadas son evidencias pendientes, no una garantía de cobertura completa de redes sociales.
