# Venti: web pública sin cuenta y gestión local

La guía completa para publicar y ver estadísticas privadas está en
[PUBLICACION_CLOUDFLARE_Y_ANALYTICS.md](PUBLICACION_CLOUDFLARE_Y_ANALYTICS.md).

## Terminal 1 · gestionar el catálogo en Ubuntu/WSL

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/dev.sh
```

Deja esta terminal abierta. Prepara PostgreSQL y Django local. Abre
`http://localhost:8000/`. Las cuentas y el contador público están suspendidos.
La comunidad y sus fuentes se conservan en la base local, con exportación privada.

## Terminal 2 · buscador para tus actualizaciones

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/search.sh
```

Se necesita para descubrir enlaces por SearXNG, no para servir la web publicada.
Mantén sus pausas y las esperas por bloqueos. Una respuesta vacía no obliga a
publicar eventos sin fecha o datos suficientes.

## Terminal 3 · preparar una actualización de la web pública

Buscar, revisar y preparar el ZIP:

```bash
cd /home/gustarting/venti/peru_eventos
./scripts/preparar_publicacion.sh --actualizar
```

Si ya actualizaste la base, preparar únicamente los archivos:

```bash
./scripts/preparar_publicacion.sh
```

Si SearXNG no está disponible:

```bash
.venv/bin/python manage.py refresh_events --searches 0
./scripts/preparar_publicacion.sh
```

Sube `dist.zip` al **mismo proyecto de Cloudflare Pages**. Solo ese paquete se
publica. No subas la carpeta del proyecto completa. Internet muestra la última
versión publicada, aunque tu computadora esté apagada.

## Vista previa opcional

En otra terminal:

```bash
cd /home/gustarting/venti/peru_eventos
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist
```

Abre `http://localhost:8080/`. Esto sirve solo la exportación pública. Finaliza la
vista previa con Ctrl+C.

## Comunidades privadas

Abre `private/comunidades.html` o `private/comunidades.md` desde el Explorador de
Windows. Son archivos locales con permisos privados, fuera de `dist` y del ZIP.
Se regeneran al actualizar o exportar. No existe una ruta web pública para ellos.

Para actualizarlos manualmente:

```bash
.venv/bin/python manage.py export_private_directory
```

## Guardar y consultar Mi agenda

1. Busca un evento y pulsa su marcador para guardarlo.
2. Abre Mi agenda; no se requiere una cuenta.
3. Vuelve a pulsar el marcador para quitarlo.

Los guardados permanecen en el mismo navegador y dirección. Se sincronizan entre
sus pestañas; no se sincronizan con otros dispositivos o navegadores. Borrar los
datos del sitio borra esa agenda local. La fecha de la tarjeta abre la ficha;
título, imagen y Ver evento abren la inscripción oficial.

## Estadísticas privadas

Activa Web Analytics en Metrics de tu proyecto Pages y publica el ZIP otra vez.
Para Google Analytics 4, crea la propiedad y copia el ID real del flujo Web:

```bash
.venv/bin/python manage.py export_site --ga4-id G-TUIDREAL
```

Sustituye el ejemplo, sube el ZIP nuevo y consulta los datos desde tus cuentas de
Cloudflare y Google. Sin un ID real, Google aún no recopila datos. La guía completa
explica tiempo real, horas, días, retrasos y privacidad de los paneles.
