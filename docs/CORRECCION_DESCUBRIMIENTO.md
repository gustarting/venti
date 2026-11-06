# Corrección del descubrimiento · 5 de noviembre de 2026

El servidor web estaba funcionando. Los fallos afectaban a la adquisición y selección de enlaces, no al inicio de Django ni al contador de visitantes.

## Causas comprobadas

- La API podía devolver HTTP 200 junto con `unresponsive_engines`. Antes se informaba `errors: 0` sin mostrar los fallos internos.
- En SearXNG, enviar `engines` junto a `categories=general` suma los motores de la categoría. Para consultar uno solo hay que omitir `categories`. Se verificó tanto en el código de la revisión instalada como con consultas reales.
- La cola procesaba primero los candidatos antiguos. Había páginas de soporte, turismo, anuncios pasados y recomendaciones de otros países.
- El validador de candidatos no reutilizaba navegador ni OCR. Exigía además una ciudad de una lista reducida, aun cuando la convocatoria publicaba otro lugar peruano.

## Cambios

1. SearXNG conserva solo Bing, Brave y DuckDuckGo. Cada consulta automática selecciona un motor. La pausa compartida por CLI/Celery es de 10 segundos por defecto.
2. PostgreSQL conserva la salud de cada motor y su próximo intento. CAPTCHA: al menos una hora; limitación de solicitudes: al menos 15 minutos; otros errores: al menos 5 minutos. Los errores repetidos aumentan la espera hasta 24 horas. No se resuelven CAPTCHA ni se evaden bloqueos.
3. Las consultas rotan entre familias. Tienen prioridad los temas con año explícito y las comunidades tecnológicas. Se conservan el vocabulario bilingüe y las consultas por nombre de comunidad.
4. La cola prioriza señales peruanas y convocatorias. Aparta navegación, turismo, soporte, eventos ya guardados y agendas internacionales sin contexto local. Un candidato de baja prioridad se conserva para revisión.
5. Los candidatos usan el mismo recorrido de extracción que las fuentes: datos estructurados, HTML, navegador si hace falta, texto PDF y PaddleOCR. Se guardan texto, método y evidencias aunque no se publique un evento. La interpretación con LLM sigue siendo opcional y requiere configurar el servicio local.
6. La publicación requiere fecha explícita, tema pertinente, organizador y evidencia peruana. Un país extranjero explícito impide publicar incluso si la ciudad se llama Lima. Una ciudad publicada dentro de un campo de ubicación puede aprovecharse sin adivinar una dirección privada. Los horarios contradictorios se marcan para reconfirmar.
7. `refresh_events` combina agendas existentes, búsqueda y validación. Puede funcionar con `--searches 0`. Los errores de los buscadores no impiden revisar enlaces ya guardados.
8. Una página informativa que repite su propia URL conserva el enlace directo de inscripción previamente verificado. Un enlace nuevo publicado explícitamente sí puede actualizarlo.

## Datos incorporados

- IA Builders Night, Chiclayo, 16 de noviembre: dirección exacta reservada a inscritos; horario por reconfirmar porque la ficha indica 18:30 y el texto 19:00.
- PERÚHACK, Lima, 21 de noviembre: extracción estructurada de la web oficial; comunidad PerúHack existente reutilizada.
- MistiHack, Arequipa, 27–28 de noviembre: fecha estructurada y organizador CAUC explícito en el HTML; sede pendiente de anuncio.
- Cajathon, Trujillo, 3–4 de diciembre: revisión del inicio, bases y formulario oficiales. El cierre de postulación es el 8 de noviembre a las 23:59; los S/ 8,000 son premios, no una tarifa.

Los cuatro registros y sus evidencias se incorporaron a `data/discovery_research.json`. `import_enrichment` y `scripts/dev.sh` pueden reproducir la carga sin duplicar los existentes. No se modificaron plantillas, estilos, iconos ni JavaScript de la web.

## Uso y límites

Sigue `GUIA_RAPIDA.md`. El comando habitual es `.venv/bin/python manage.py refresh_events`. El modo local requiere que PostgreSQL esté iniciado; `scripts/dev.sh` lo prepara. SearXNG se inicia con `scripts/search.sh`.

Los buscadores externos pueden seguir limitando peticiones. Una pausa no garantiza que desaparezca un CAPTCHA. Los fallos de certificados, robots y HTTP 403 se registran conservando las verificaciones. Las redes sociales que exigen acceso no se convierten en eventos usando solo fragmentos de búsqueda.

Validación y respaldo de esta intervención: `.runtime/discovery-repair/`. Incluye la copia de PostgreSQL, inventario del catálogo anterior, hashes de los archivos de interfaz, informes reales, pruebas y una comprobación de PaddleOCR con la imagen existente.

Resultado comprobado: 222 eventos totales y 105 próximos; los 218 IDs anteriores siguen presentes. Los 93 archivos de interfaz conservan sus hashes. Agenda, comunidades y salud respondieron HTTP 200. Repetir `import_enrichment` creó 0 eventos, 0 comunidades y 0 fuentes. La suite de 117 pruebas pasó; después de añadir la protección del enlace de inscripción, las 38 pruebas de regresión de extracción, importación e identidad también pasaron. El informe final está en `.runtime/discovery-repair/final-report.json`.

Referencias: [API de búsqueda de SearXNG](https://docs.searxng.org/dev/search_api.html), [configuración de motores](https://docs.searxng.org/admin/settings/settings_engines.html), [configuración de búsqueda](https://docs.searxng.org/admin/settings/settings_search.html).
