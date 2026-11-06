# Verificación de la ampliación nacional

Consulta: 2026-10-11T07:13:47.444619+00:00.

- Django y PostgreSQL real; vista previa http://localhost:8000.
- 91 eventos futuros, 91 con evidencias de consulta; sin límite superior de fecha. La fecha publicada más lejana es 2027-07-15.
- 24 temas, incluyendo Hardware, Networking e IT; filtros de tipo, ciudad y moneda PEN.
- 198 referencias de comunidades; 208 fuentes, 192 con consulta registrada.
- 12 actividades de pago, 10 con importe positivo explícito en soles; 28 hallazgos pendientes de fecha o condiciones.
- Tres anuncios duplicados relacionados sin borrar sus IDs ni datos privados.
- 45 pruebas Django aprobadas con PostgreSQL temporal. Incluyen instalación limpia, importaciones repetidas, eventos más allá de 120 días, precios y monedas, ciudades, discrepancias y duplicados. Se volvió a comprobar la restauración limpia tras incorporar los dos últimos cursos.
- check y makemigrations --check: sin incidencias. Estáticos de producción recopilados.
- check --deploy en modo producción: advertencia opcional security.W021, HSTS preload sin activar.
- Home: 16 consultas SQL para hasta 36 tarjetas con relaciones precargadas.
- Chromium: búsquedas, temas, fechas, tipos, soles, Cusco/Cuzco, .ics, registro, favoritos, recordatorios, logout, fuentes regionales y pendientes comprobados.
- Escritorio 1440px y móvil 390px sin desbordamiento horizontal ni errores JavaScript. Cuenta temporal de prueba eliminada.

## Alcance y límites

Las búsquedas públicas y fuentes regionales están en [INVESTIGACION_NACIONAL.md](INVESTIGACION_NACIONAL.md). Cero resultados en una ciudad no significa que no existan actividades; las publicaciones privadas o no indexadas pueden quedar fuera. No se eludieron robots, bloqueos ni login.

Los cursos o anuncios sin fechas completas se conservan como pendientes. Los eventos que ya iniciaron permanecen en el archivo, fuera de la agenda futura. La programación de 48 horas requiere Redis, trabajador y Beat activos; no se arrancaron esos servicios ni Docker en esta sesión. El correo local usa consola: no se enviaron emails reales.

Los archivos originales permanecen intactos. Las capturas actualizadas están en esta carpeta; la exportación de datos públicos está en [upcoming_events.csv](../data/upcoming_events.csv).
