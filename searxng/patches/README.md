# Corrección local de DuckDuckGo

`duckduckgo-result-links.patch` corrige el `IndexError` de la revisión fijada en
`searxng/REVISION` (SearXNG, AGPL-3.0-or-later). Un bloque sin enlace ya no elimina
los resultados válidos de la página. Si todos los bloques son ilegibles, conserva
un error explícito del proveedor; no se presenta como una búsqueda sin resultados.
El manejo de CAPTCHA se conserva.

`scripts/search.sh` aplica el parche de forma idempotente y detecta si una revisión
nueva requiere revisarlo. No actualiza SearXNG ni sus dependencias sin control.
Para revertirlo, con SearXNG detenido:

```bash
git -C .runtime/searxng apply --reverse ../../searxng/patches/duckduckgo-result-links.patch
```

El lanzador local utiliza `REMOTE_ADDR` para completar `X-Real-IP` dentro de WSGI.
Se ejecuta en `127.0.0.1:8888`, sin proxy. No toma direcciones reenviadas del cliente.
La configuración de Compose conserva su entrada y su red independientes.
