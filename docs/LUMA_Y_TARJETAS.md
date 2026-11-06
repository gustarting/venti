# Agenda completa, tarjetas compactas y revisión de Luma

Actualización realizada el 25 de octubre de 2026, hora de Perú.

## Interfaz

- Todos los resultados que cumplen los filtros aparecen en la misma página. No hay botón «Siguiente», límite de 24 ni carga infinita que requiera otra acción.
- Se mantiene Lima por defecto y todas las modalidades. «Todo el Perú» conserva su selección al enviar el formulario.
- Tres columnas en escritorio; se conserva la adaptación existente a tabletas y móviles.
- Altura de tarjetas reducida **20,5 % en promedio** en la comparación a 1440 px con las tarjetas medidas antes del cambio. La altura depende del título y los datos; no se corta información para imponer una altura fija.
- Las imágenes conservan sus dimensiones y proporción. Se compactaron espaciados y tipografía del contenido, y se retiró «Fuente consultada» de las tarjetas.
- El cuerpo de la tarjeta, imagen, título y «Ver evento» abren el enlace de inscripción en una pestaña nueva, manteniendo Venti abierta. Los temas de las tarjetas son etiquetas informativas; los filtros siguen disponibles en el buscador.
- El icono de guardar sigue abriendo la ficha interna, donde están la descripción, requisitos, evidencias y opciones de guardado. Las fichas conservan sus URLs.

## Revisión de los 18 eventos

Se consultó cada convocatoria pública, además de la referencia del [mapa tecnológico de Luma](https://luma.com/tech/map). Los 18 eventos están en Lima y tienen imagen publicada. Se añadieron **Open Lab PUCP** y **Diez años de BioActiva**, y se actualizaron los otros 16 sin crear duplicados.

| Convocatoria | Fecha y hora de inicio en Perú |
|---|---|
| [Del dato a la nube: Introducción a SQL y AWS](https://luma.com/5z2nzojb) | 29/10/2026, 16:00 |
| [Replit Building Nights](https://luma.com/qgaydqcv) | 29/10/2026, 18:30 según calendario |
| [Fuera del roadmap](https://luma.com/f2ptbq3s) | 29/10/2026, 19:00 |
| [BBQ Tech Lima](https://luma.com/uf2koc4q) | 29/10/2026, 19:30 |
| [Open Lab PUCP](https://luma.com/suxhjao9) | 30/10/2026, 09:30 |
| [LA DECANATRÓN UNMSM 2](https://luma.com/h86j8avw) | 30/10/2026, 11:00 |
| [¿Cómo ganar hackathons?](https://luma.com/yfdilavj) | 30/10/2026, 13:00 |
| [CSH CONFERENCE 2026](https://luma.com/uba0k6n2) | 31/10/2026, 08:00 |
| [Blueprint #03](https://luma.com/j7oqny7d) | 03/11/2026, 18:00 |
| [Diez años de BioActiva](https://luma.com/qton7i22) | 05/11/2026, 17:00 |
| [EL FUTURO ES EXPERIENCIA](https://luma.com/6942nuls) | 05/11/2026, 19:00 |
| [Notion Students Summit](https://luma.com/p3rwlp1b) | 07/11/2026, 14:50 |
| [The Hunter Games](https://luma.com/3vfk6euj) | 09/11/2026, 17:00 |
| [Java Lima Meetup #1](https://luma.com/69xm4soe) | 13/11/2026, 18:00 |
| [Peru Healthtech Forum 2026](https://luma.com/qae4q25k) | 14/11/2026, 08:00 |
| [Peru Japan Startup Forum 2026](https://luma.com/9qy5vcu8) | 18/11/2026, 16:00 |
| [VI CNR UNI](https://luma.com/lg90rvqq) | 27/11/2026, 11:00 |
| [SEMCOMP 2026](https://luma.com/cykb4w6b) | 30/11/2026, 10:00; otras jornadas el 02 y 04/12 |

La ficha de SQL/AWS conserva su ID y enlace interno, pero ahora muestra la fecha confirmada del 29/10, el enlace vigente y **Lista de espera**. Replit muestra **Cupos agotados**. Los nombres publicados de los anfitriones y los requisitos de aprobación se incorporaron a las fichas.

Se conservaron condiciones importantes: consumo mínimo en Fuera del roadmap; invitación y aprobación para estudiantes UTEC en Blueprint; registros de espectadores en los torneos de robótica; documentación de ingreso para visitantes externos en el conversatorio de PUCP. Las sedes cuya dirección exacta no se publica permanecen por confirmar.

Dos diferencias dentro de las propias convocatorias quedan anotadas: Replit anuncia 18:30 en el calendario y 19:00 en su descripción; ZeroQ identifica un hotel de Miraflores, pero menciona otra dirección en San Isidro. No se inventaron cupos disponibles a partir de los contadores de asistentes ni se recopilaron sus datos.

## Datos y validación

Después de esta carga hay **99 eventos próximos nacionales y 82 visibles al seleccionar Lima**. El incremento de Lima incluye los dos eventos nuevos y la asignación a Lima de Peru Japan Startup Forum, que antes tenía la ciudad vacía. Los conteos cambiarán con el paso de las fechas.

Se preservaron los IDs, slugs y huellas de los 177 registros anteriores, los eventos guardados y todos los campos de los 161 eventos ajenos a esta revisión. Repetir la importación no creó eventos ni evidencias adicionales. Las evidencias anteriores siguen disponibles.

Validación: **71 pruebas aprobadas**, comprobación de configuración y migraciones, y navegación real en Chromium. Se verificaron clics en cuerpo, imagen, título, «Ver evento» y guardar; todos los resultados nacionales y de Lima; filtros; tres columnas; dimensiones de imágenes; y ausencia de desbordamiento horizontal a 390 y 320 px. No se detectaron errores de JavaScript.

- `data/luma_map_review.json`: convocatorias, resúmenes, condiciones, imágenes, fuentes y fechas de consulta.
- `data/luma_events.csv`: exportación de los 18 eventos revisados.
- `data/upcoming_events.csv`: catálogo futuro actualizado.
- `docs/cards-luma-verification.json`: resultados del navegador y medida de reducción.
- `.runtime/luma-card-review/before/`: respaldo local previo a la modificación.

```bash
.venv/bin/python manage.py migrate
.venv/bin/python manage.py import_discovery --path data/luma_map_review.json --refresh-existing
.venv/bin/python manage.py collectstatic --noinput
```

La carga conserva la fecha real de consulta; no simula una nueva investigación al repetirla. La revisión fue de las 18 convocatorias proporcionadas, no una integración automática del mapa completo de Luma. El rastreo periódico sigue dependiendo de las fuentes habilitadas y de los servicios Celery existentes.
