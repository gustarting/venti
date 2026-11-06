---
name: Venti
description: Agenda tecnológica oscura, compacta y legible.
colors:
  bg: "#17161c"
  panel: "#211f29"
  raised: "#302c3c"
  line: "#413b4e"
  control-line: "#80768f"
  text: "#f2f0f5"
  muted: "#bbb3c8"
  accent: "#d1e59a"
  accent-hover: "#e0efb6"
  on-accent: "#242c16"
  accent-soft: "#303827"
  poster: "#312a3d"
  poster-text: "#e1d7ed"
  warning: "#e8c997"
  warning-bg: "#3b3428"
  danger: "#f1b4ab"
  danger-bg: "#412e2d"
  secondary: "#d0bdef"
  secondary-hover: "#e2d4f7"
  secondary-soft: "#352d45"
  secondary-line: "#9783b2"
  success: "#a6d4ba"
  success-bg: "#243a31"
typography:
  headline:
    fontFamily: "Sora, Segoe UI, sans-serif"
    fontSize: "2.5rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-.035em"
  hero:
    fontFamily: "Sora, Segoe UI, sans-serif"
    fontSize: "clamp(1.5rem, 2.4vw, 1.875rem)"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-.025em"
  section:
    fontFamily: "Sora, Segoe UI, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-.025em"
  card-title:
    fontFamily: "Sora, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.45
    letterSpacing: "-.01em"
  body:
    fontFamily: "Source Sans 3, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  button:
    fontFamily: "Source Sans 3, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 650
    lineHeight: 1.4
  body-sm:
    fontFamily: "Source Sans 3, Segoe UI, sans-serif"
    fontSize: ".875rem"
  help:
    fontFamily: "Source Sans 3, Segoe UI, sans-serif"
    fontSize: ".8125rem"
    lineHeight: 1.5
  caption:
    fontFamily: "Source Sans 3, Segoe UI, sans-serif"
    fontSize: ".75rem"
rounded:
  tag: "4px"
  compact: "6px"
  control: "8px"
  button: "10px"
  panel: "14px"
  pill: "999px"
spacing:
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "20px"
  xl: "24px"
  section: "40px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    padding: "10px 20px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
    textColor: "{colors.on-accent}"
  button-secondary:
    backgroundColor: "{colors.secondary-soft}"
    textColor: "{colors.secondary}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    padding: "10px 20px"
  button-secondary-hover:
    backgroundColor: "{colors.secondary}"
    textColor: "{colors.bg}"
  button-subtle:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    padding: "10px 20px"
  button-danger:
    backgroundColor: "{colors.danger-bg}"
    textColor: "{colors.danger}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    padding: "10px 20px"
  button-icon:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    rounded: "{rounded.control}"
    height: "40px"
    width: "40px"
    padding: "0"
  input:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    padding: "11px 12px"
    typography: "{typography.body}"
  navigation:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.muted}"
    typography: "{typography.body-sm}"
  chip:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.muted}"
    rounded: "{rounded.tag}"
    padding: "4px 8px"
    size: ".8125rem"
  event-card:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    rounded: "{rounded.panel}"
  quick-filter:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    padding: "9px 16px"
    size: ".8125rem"
---
# Design System: Venti

## Overview

**Creative North Star: "Programa de conferencias compacto"**

Venti conserva la preferencia confirmada por una apariencia oscura con menos neón. La tinta ciruela y el blanco suave sostienen la lectura; el citrón señala acciones principales, la lavanda articula controles secundarios y el menta comunica estados confirmados o gratuitos.

La agenda prioriza encontrar un evento y leer sus condiciones. Las imágenes pertenecen a sus organizadores; cuando faltan, la fecha y el tipo ocupan el espacio reservado. La tipografía propia, la navegación compacta y los estados visibles forman un sistema compartido entre agenda, detalle, fuentes y cuenta.

**Key Characteristics:**
- Superficies oscuras y planas, con separación tonal y bordes visibles.
- Sora para títulos; Source Sans 3 para lectura y controles.
- Acciones consistentes y mejora progresiva accesible.

La fuente normativa es la implementación en `static/app.css`, `static/fonts/fonts.css`, `static/app.js` y las plantillas compartidas. Los tokens anteriores reflejan esa implementación; la estrategia específica de la portada permanece en `.impeccable/surfaces/templates-events-home-html.md`.

## Colors

### Primary
El citrón (`accent`) identifica la acción principal y el foco; `on-accent` aporta tinta legible sobre él. `accent-hover` refuerza la interacción y `accent-soft` contiene selecciones y avisos de progreso.

### Secondary
La lavanda (`secondary`) une acciones secundarias, fechas y enlaces. Su superficie y borde (`secondary-soft`, `secondary-line`) distinguen controles delineados, y `secondary-hover` aclara enlaces al pasar el puntero.

### Tertiary
El menta (`success`, `success-bg`) identifica estados confirmados y precios gratuitos. El ámbar (`warning`, `warning-bg`) indica fechas tentativas o acceso limitado; el coral (`danger`, `danger-bg`) identifica errores y acciones destructivas. Cada estado conserva texto explícito.

Por petición del propietario, los eventos de varios días también usan coral en un distintivo con el rango `de 05/11 - 07/11`. Aparece en tarjetas y detalle, con números tabulares; si cruza de año, incluye ambos años. El texto distingue este rango de los avisos de error. Los encuentros en curso permanecen en la agenda hasta su último día inclusive y se agrupan en el día, semana o mes actual.

### Neutral
La tinta ciruela (`bg`) es el fondo; `panel` agrupa contenido y `raised` eleva controles por tono. `line` separa superficies y `control-line` hace identificables los campos. `text` y `muted` organizan lectura principal y secundaria. `poster` y `poster-text` sostienen la alternativa tipográfica de una imagen ausente.

**The Semantic Color Rule.** El citrón identifica acciones y foco; la lavanda distingue acciones secundarias; el menta comunica estados confirmados o gratuitos.

## Typography

**Display Font:** Sora, con Segoe UI y sans-serif como respaldo.
**Body Font:** Source Sans 3, con Segoe UI y sans-serif como respaldo.

Ambas familias son variables, normales, con pesos disponibles 400–700. Se sirven como WOFF2 locales con `font-display: swap`, subconjuntos Latin y Latin Extended; los dos archivos Latin se precargan. Sus licencias y procedencia están en `static/fonts/`. No hay solicitudes tipográficas remotas en ejecución.

Los títulos usan peso 600. El titular de detalle usa el rol `headline` y baja a 2rem en móvil; fuentes y agenda guardada comparten su tamaño, con interlineado 1.3. La portada usa `hero` y 1.5rem hasta 700 px; la introducción no domina los resultados. Los títulos de tarjeta usan `card-title`, con palabras largas ajustables. Los títulos generales de segundo nivel usan `section`; las secciones del detalle usan 1.375rem.

Cuerpo y campos usan `body`; el texto de detalle admite hasta 70ch e interlineado 1.75. Botones usan `button`; texto auxiliar y metadatos usan `body-sm` y `caption`. La ayuda de formularios usa `help`, con listas dentro del bloque de ayuda. Precios, fechas destacadas y recuentos usan números tabulares. El formulario de registro agrupa campos con `form.as_div`, manteniendo ayuda y errores asociados.

## Layout

El contenedor compartido mide como máximo 1280 px, con 40 px de margen interior; desde 1450 px aumenta a 1376 px. El margen interior baja a 26 px hasta 900 px, 20 px hasta 700 px y 16 px hasta 360 px. El sistema admite pantallas de 320 px.

La navegación es fija al desplazar y mide 30 px más 1 px de borde en escritorio con puntero fino. Hasta 700 px, la barra cerrada mide 48 px más borde y despliega la navegación debajo. Con puntero grueso y ancho desde 701 px, barra y enlaces tienen un mínimo de 44 px; las acciones de cuenta, 40 px. Sin JavaScript, todos los enlaces móviles siguen visibles y la cabecera crece con ellos.

La cuadrícula de eventos pasa de tres a dos columnas hasta 900 px y a una hasta 560 px. Su separación habitual es 24 px, baja a 18 px hasta 1100 px y usa 20 px hasta 700 px. El detalle dispone de contenido y columna lateral de 320 px; se apila hasta 700 px. Los formularios de cuenta tienen ancho máximo de 480 px.

La portada mantiene orden cronológico y 24 eventos por página. Buscar es la acción principal; ciudad y fecha permanecen visibles, mientras los filtros secundarios se agrupan en un `details` nativo. Los filtros se aplican explícitamente y los enlaces GET conservan búsqueda, multiselección y agrupación; un cambio de filtro reinicia la página. Los filtros activos se pueden quitar individualmente.

## Elevation & Depth

Las superficies no usan sombras. La profundidad procede de tonos, bordes y posición: la cabecera permanece sobre el contenido, el menú móvil se despliega sobre él y las tarjetas ganan contraste de borde al pasar el puntero o recibir foco. No se añade brillo decorativo.

**The Visible Content Rule.** Las tarjetas son visibles por defecto; sin JavaScript, sin las API de animación, con movimiento reducido o al recibir foco, el contenido permanece inmediatamente accesible.

## Shapes

Las superficies principales usan esquinas de `panel`, botones de `button`, campos y controles de `control`, etiquetas de `tag` y filtros rápidos de `pill`. Los controles compactos de cuenta en escritorio usan `compact`. Bordes de 1 px mantienen la estructura. Los carteles reservan relación 16:9; sus esquinas superiores siguen el contorno interior de la tarjeta (13 px).

## Components

### Agenda pública sin cuenta · 6 de noviembre de 2026

La navegación pública se reduce a Explorar eventos y Mi agenda. No aparecen
Comunidades, login, registro, recordatorios de cuenta ni contador de visitantes.
El directorio se conserva en archivos locales fuera de la publicación.

El marcador es un botón con `aria-pressed`: cambia a lavanda al guardar y permanece
sincronizado entre pestañas del mismo navegador. La fecha de la tarjeta abre la
ficha; título, imagen y Ver evento conservan la inscripción externa. Mi agenda
explica que los datos pertenecen a ese navegador y muestra estados vacíos, de carga
y error reales. No se comunica guardado hasta que la escritura se completa.

La exportación estática conserva las plantillas y la paleta; filtros y agenda se
resuelven con un catálogo público local al sitio. Las fechas se evalúan en hora
de Perú, incluido el último día de un evento. La analítica se consulta fuera de
la interfaz, en las cuentas privadas del propietario.

### Buttons
Los botones primarios son rellenos de citrón, los secundarios usan lavanda delineada, los sutiles son transparentes con borde y las acciones destructivas usan coral. Comparten tamaño mínimo de 46 px, separación interior del token y peso 650. La variante pequeña mide al menos 38 px y usa 7 px × 14 px de relleno. En la cabecera de escritorio, las acciones pequeñas se compactan a 26 px, con 2 px × 10 px de relleno.

Los estados de color cambian en 160 ms. Al presionar, el botón se desplaza 1 px durante 120 ms; movimiento reducido elimina ese desplazamiento y conserva respuesta de color. Deshabilitado usa opacidad .55 y cursor de indisponibilidad. Los botones de icono tienen 40 px por lado; guardar usa lavanda cuando está activo. Los SVG son propios y mantienen un trazo coherente.

### Inputs / Fields
Los campos usan fondo de tinta, borde identificable, radio de control y relleno de 11 px × 12 px. El borde cambia a lavanda al pasar el puntero y a citrón al enfocar. El foco visible compartido tiene contorno de citrón de 2 px, separado 4 px. Ayuda y errores permanecen legibles junto a su campo; los errores usan coral. La búsqueda comunica progreso sin bloquear la recuperación del historial.

### Navigation
Los enlaces de escritorio tienen texto secundario y subrayado de citrón de 2 px en la página actual. El menú móvil cambia a una columna, con enlaces de al menos 44 px y selección tonal. La mejora JavaScript sincroniza `aria-expanded` y visibilidad; Escape cierra y devuelve el foco al botón, y hacer clic fuera o mover el foco fuera del menú lo cierra. Sin JavaScript se muestra toda la navegación.

### Chips
Las etiquetas informativas usan superficie elevada y radio corto. Los filtros rápidos son cápsulas delineadas; seleccionados usan citrón sobre su superficie tenue. Los filtros activos incluyen una acción para retirarlos. Las etiquetas de estado usan menta, ámbar o neutro con texto explícito.

### Cards / Containers
Las tarjetas de evento usan superficie de panel, borde de separación y el radio compartido. Al pasar el puntero o enfocar contenido, borde y acción de lectura se refuerzan con lavanda. La imagen ocupa 16:9 con recorte de portada; el detalle contiene el cartel completo sin recortarlo. Miniaturas WebP, `srcset`, carga diferida y espacio reservado limitan descarga y saltos. Un fallo de imagen recupera la alternativa de fecha y tipo.

La entrada de eventos usa Web Animations API: opacidad .6→1 y desplazamiento vertical 12→0 px, duración 440 ms y curva `cubic-bezier(.16, 1, .3, 1)`. Las tarjetas se agrupan de tres en tres en orden DOM; solo las visibles en cada notificación reciben demoras 0/70/140 ms dentro de su grupo. Cada tarjeta entra una sola vez al superar el umbral .08. En móvil no se espera a las otras tarjetas del grupo. La cuadrícula y el contenido no cambian para representar lotes.

El foco cancela la animación de su tarjeta. Activar movimiento reducido cancela entradas en curso y desconecta la observación; desactivarlo permite observar tarjetas aún no reproducidas. La animación nunca sustituye al foco ni a los estados de los controles.

## Do's and Don'ts

### Do:
- Do conservar las imágenes y la evidencia reales de cada organizador.
- Do mantener búsqueda, navegación y contenido accesibles sin JavaScript.
- Do conservar foco visible, etiquetas, contraste y campos de 16 px en móvil.
- Do usar los mismos tokens y estados en agenda, detalle, fuentes y cuenta.

### Don't:
- Don't cargar fuentes ni scripts remotos en tiempo de ejecución.
- Don't ocultar tarjetas mientras esperan una animación.
- Don't ejecutar entradas con movimiento reducido ni animar una tarjeta que recibe foco.
- Don't inventar carteles, fechas ni estados para completar una composición.
