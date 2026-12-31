"""Build a portable public site from an explicit allowlist, without the database."""

import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory, override_settings
from django.urls import resolve
from django.utils import timezone

from events import views
from events.models import CrawlRun, Event
from events.services.private_directory import (
    atomic_private_file,
    export_private_directory,
)
from events.services.public_catalog import catalog

MARKER = "venti-build.json"


def public_config(site_url=None, ga4_id=None, persist=True):
    path = settings.BASE_DIR / "data/public_site.json"
    config = json.loads(path.read_text()) if path.exists() else {}
    if site_url is not None:
        config["site_url"] = site_url.rstrip("/")
    if ga4_id is not None:
        config["ga4_measurement_id"] = ga4_id.strip().upper()
    url = config.get("site_url", "https://perueventos.pages.dev")
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
        or parts.port not in (None, 443)
    ):
        raise ValueError(
            "Usa la URL HTTPS pública de tu sitio, sin rutas ni credenciales."
        )
    identity = config.get("ga4_measurement_id", "")
    if identity and not re.fullmatch(r"G-[A-Z0-9]{6,20}", identity):
        raise ValueError(
            "El ID de Google Analytics debe tener el formato G-…; no se necesitan claves privadas."
        )
    config = {"site_url": url.rstrip("/"), "ga4_measurement_id": identity}
    if persist and (site_url is not None or ga4_id is not None):
        atomic_private_file(path, json.dumps(config, indent=2) + "\n")
    return config


def build_static_site(
    output=None, site_url=None, ga4_id=None, refresh_private=True, persist_config=True
):
    output = Path(output or settings.BASE_DIR / "dist").resolve()
    private = Path(settings.PRIVATE_DIRECTORY_PATH).resolve()
    forbidden = [
        settings.BASE_DIR,
        settings.BASE_DIR / "templates",
        settings.BASE_DIR / "static",
        settings.STATIC_ROOT,
        private,
        settings.BASE_DIR / ".runtime",
    ]
    if (
        any(
            output == Path(root).resolve()
            or output.is_relative_to(Path(root).resolve())
            for root in forbidden[1:]
        )
        or output == settings.BASE_DIR.resolve()
        or private.is_relative_to(output)
    ):
        raise ValueError(
            "La carpeta de publicación debe estar separada del código y del directorio privado."
        )
    if output.exists() and (
        output.is_symlink()
        or (any(output.iterdir()) and not (output / MARKER).is_file())
    ):
        raise ValueError(
            "La carpeta ya contiene archivos ajenos a una exportación de Venti; elige otra carpeta."
        )
    config = public_config(site_url, ga4_id, persist=persist_config)
    if refresh_private:
        export_private_directory()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".venti-build-", dir=output.parent))
    factory = RequestFactory()
    # When the sources were last read: shown in the footer, unlike the build date.
    checked_at = (
        CrawlRun.objects.filter(status__in=["ok", "empty"])
        .order_by("-finished_at")
        .values_list("finished_at", flat=True)
        .first()
    )

    def request(path):
        value = factory.get(path)
        value.user = AnonymousUser()
        value.static_site = True
        value.ga4_measurement_id = config["ga4_measurement_id"]
        value.data_checked_at = checked_at
        value.resolver_match = resolve(path)
        return value

    def write(path, text):
        target = temporary / path
        if not target.resolve().is_relative_to(temporary.resolve()):
            raise ValueError("Ruta de publicación no válida.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    try:
        storage = {
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
            },
        }
        with override_settings(
            PUBLIC_ACCOUNTS_ENABLED=False,
            PRESENCE_ENABLED=False,
            STATIC_URL="/static/",
            STORAGES=storage,
        ):
            write("index.html", views.home(request("/")).content.decode())
            write("busqueda.json", views.search_suggestions(request("/busqueda.json")).content.decode())
            write(
                "guardados/index.html",
                views.saved(request("/guardados/")).content.decode(),
            )
            write(
                "404.html",
                render_to_string("events/not_found.html", request=request("/")),
            )
            data = catalog()
            write(
                "eventos.json",
                json.dumps(data, ensure_ascii=False, separators=(",", ":")),
            )
            routes = ["/", "/guardados/"]
            for event in Event.objects.filter(
                is_published=True, superseded_by__isnull=True
            ):
                path = event.get_absolute_url()
                write(
                    path.strip("/") + "/index.html",
                    views.detail(request(path), event.slug).content.decode(),
                )
                calendar_path = path + "calendario.ics"
                write(
                    calendar_path.strip("/"),
                    views.ical(request(calendar_path), event.slug).content.decode(),
                )
                routes.append(path)
            source_static = settings.BASE_DIR / "static"
            for file in source_static.rglob("*"):
                if file.is_symlink():
                    raise ValueError("No se publican enlaces simbólicos desde static.")
                if file.is_file() and file.suffix.lower() in {
                    ".js",
                    ".css",
                    ".woff2",
                    ".woff",
                    ".svg",
                    ".png",
                    ".jpg",
                    ".jpeg",
                    ".webp",
                    ".ico",
                    ".txt",
                    ".json",
                }:
                    relative = file.relative_to(source_static)
                    # Presence is paused; there is no backend or identity cookie.
                    if relative.name in {"presence.js", "presence.css"}:
                        continue
                    destination = temporary / "static" / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(file, destination)
            directives = "default-src 'self'; script-src 'self' https://static.cloudflareinsights.com"
            if config["ga4_measurement_id"]:
                directives += " https://www.googletagmanager.com"
            directives += "; style-src 'self'; img-src 'self' data: https:; font-src 'self'; connect-src 'self' https://cloudflareinsights.com"
            if config["ga4_measurement_id"]:
                directives += " https://*.google-analytics.com https://*.google.com https://www.googletagmanager.com"
            directives += "; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
            write(
                "_headers",
                f"/*\n  Content-Security-Policy: {directives}\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n  Cache-Control: public, max-age=0, must-revalidate\n/static/*\n  Cache-Control: public, max-age=3600\n/eventos.json\n  Cache-Control: public, max-age=0, must-revalidate\n",
            )
            redirects = [
                f"{event.get_absolute_url()} {event.superseded_by.get_absolute_url()} 301"
                for event in Event.objects.filter(
                    superseded_by__isnull=False
                ).select_related("superseded_by")
                if event.superseded_by.is_published
            ]
            write("_redirects", "\n".join(redirects) + "\n")
            write(
                "robots.txt",
                f"User-agent: *\nAllow: /\nSitemap: {config['site_url']}/sitemap.xml\n",
            )
            write(
                "sitemap.xml",
                '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + "".join(
                    f"<url><loc>{xml_escape(config['site_url'] + path)}</loc></url>"
                    for path in routes
                    if path != "/guardados/"
                )
                + "</urlset>",
            )
            manifest = {
                "kind": "venti-public-export",
                "generated_at": timezone.now().isoformat(),
                "events": len(data["events"]),
                "site_url": config["site_url"],
                "google_analytics_configured": bool(config["ga4_measurement_id"]),
            }
            write(MARKER, json.dumps(manifest, indent=2) + "\n")
        if output.exists():
            shutil.rmtree(output)
        temporary.rename(output)
        archive = output.with_suffix(".zip")
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
            for file in output.rglob("*"):
                if file.is_file():
                    zipped.write(file, file.relative_to(output))
        return {
            **manifest,
            "directory": str(output),
            "zip": str(archive),
            "files": sum(file.is_file() for file in output.rglob("*")),
            "zip_bytes": archive.stat().st_size,
        }
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
