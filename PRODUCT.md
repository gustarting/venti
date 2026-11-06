# Venti

<!-- impeccable:product-schema 1 -->

## Platform

web

## Usuarios y tarea principal
Personas que buscan próximos eventos tecnológicos en Perú, incluidas comunidades,
estudiantes y profesionales. Deben poder encontrar un encuentro por tema, ciudad,
fecha, modalidad y precio; revisar su fuente; guardarlo o añadirlo al calendario.
El uso desde móviles y conexiones limitadas es una hipótesis de diseño que orienta
la interfaz adaptable, no una conclusión de analítica de usuarios.

## Encargo del propietario
Mejorar colores, botones y experiencia de búsqueda del proyecto existente. Mostrar
una imagen de cada evento cuando su fuente publique una. Priorizar carga rápida
y mantener informados a los visitantes sobre eventos próximos. El propietario
autoriza usar las guías de Impeccable y seleccionar otras skills según criterio.

## Verdad del producto
Django 5.2, plantillas HTML renderizadas en servidor, PostgreSQL y JavaScript
progresivo. Fuentes públicas con evidencia. No inventar eventos, fechas, imágenes,
precios, cupos, actualizaciones ni estados de inscripción. Las fechas tentativas
y la información desconocida permanecen explícitas. Hora de Perú, America/Lima.
Las imágenes son opcionales y pertenecen a sus respectivas fuentes.

## Restricciones
Por decisión del propietario del 6 de noviembre de 2026, la web pública contiene
la agenda con filtros, fichas y Mi agenda sin cuenta. Guardar usa el almacenamiento
del navegador y no sincroniza dispositivos. Login, registro, administración pública,
recordatorios y reportes de cuenta quedan suspendidos; se conservan sus datos.
Comunidades e investigación se exportan a HTML/Markdown locales con permisos privados
y ninguna ruta pública. El contador público queda oculto.

La edición y búsqueda de fuentes permanecen en Django/PostgreSQL local. Cloudflare
Pages recibe solo HTML, datos públicos, CSS, JS e ICS mediante una exportación
explícita. La versión estática usa JavaScript para filtros y guardados; la agenda
local sigue ofreciendo búsqueda GET. No se añade un framework frontend ni fuentes
tipográficas remotas. Las solicitudes de visitantes nunca rastrean fuentes.

Las estadísticas se consultan en los paneles privados de Cloudflare y Google
Analytics 4. El código de GA4 solo se activa al configurar el ID real del propietario;
un paquete sin ID no recopila datos de Google. No se muestran métricas privadas
en la página pública.

## Accesibilidad
Navegación por teclado, foco visible, etiquetas de formularios, contraste medido,
texto legible y diseño que soporte pantallas de 320 px. Movimiento reducido
cuando el visitante lo solicita. Errores y ausencia de resultados con recuperación.

## Preferencia visual confirmada
El propietario prefiere conservar una apariencia oscura, con menos neón.
