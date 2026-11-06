"""Read event artwork from published metadata; never fetch during page rendering."""

import ipaddress
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.conf import settings
from django.templatetags.static import static


def image_url(value, base_url=""):
    """Accept schema.org ImageObject, a list, or a public HTTPS image URL."""
    if isinstance(value, list):
        return next((url for item in value if (url := image_url(item, base_url))), "")
    if isinstance(value, dict):
        return image_url(value.get("contentUrl") or value.get("url") or "", base_url)
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        url = urljoin(base_url, value.strip())
        parts = urlsplit(url)
        URLValidator(schemes=["https"])(url)
        host = (parts.hostname or "").lower().rstrip(".")
        if len(url) > 1200 or parts.username or parts.password or parts.port not in (443, None):
            return ""
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".localhost", ".internal", ".test")):
            return ""
        try:
            if not ipaddress.ip_address(host).is_global:
                return ""
        except ValueError:
            if "." not in host:
                return ""
        return url
    except (ValueError, ValidationError):
        return ""


def validate_image_url(value):
    if value and not image_url(value):
        raise ValidationError("Usa la URL HTTPS pública de la imagen del evento.")


def page_image(soup, url):
    for selector in ('meta[property="og:image:secure_url"]', 'meta[property="og:image"]', 'meta[name="twitter:image"]'):
        meta = soup.select_one(selector)
        if meta and (result := image_url(meta.get("content", ""), url)):
            return result
    return ""


@lru_cache(maxsize=1)
def _asset_manifest(path, modified):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def image_sources(url):
    """Use prebuilt WebP variants when available; otherwise retain the source URL."""
    url = image_url(url)
    result = {"full": url, "small": url, "srcset": ""}
    if not url:
        return result
    # Luma publishes Cloudflare transformation URLs. Ask that same CDN for
    # smaller variants, preserving the published crop and all other parameters.
    parts = urlsplit(url)
    if parts.hostname == "images.lumacdn.com" and parts.path.startswith("/cdn-cgi/image/"):
        parameters, separator, asset = parts.path[len("/cdn-cgi/image/"):].partition("/")
        if not separator or not asset:
            return result
        options = dict(option.split("=", 1) for option in parameters.split(",") if "=" in option)
        try:
            original_width = int(options.get("width", 0))
            original_height = int(options.get("height", 0))
            if original_width > 0:
                variants = []
                for width in sorted({min(480, original_width), min(960, original_width)}):
                    resized = {**options, "width": str(width)}
                    if original_height:
                        resized["height"] = str(round(original_height * width / original_width))
                    path = "/cdn-cgi/image/" + ",".join(f"{key}={value}" for key, value in resized.items()) + "/" + asset
                    variants.append((width, parts._replace(path=path).geturl()))
                result = {"small": variants[0][1], "full": variants[-1][1], "srcset": ", ".join(f"{src} {width}w" for width, src in variants)}
        except (ValueError, ZeroDivisionError):
            pass
    path = settings.BASE_DIR / "data/event_image_assets.json"
    if not path.exists():
        return result
    key = hashlib.sha256(url.encode()).hexdigest()[:20]
    variants = _asset_manifest(str(path), path.stat().st_mtime_ns).get(key, [])
    available = []
    for variant in variants:
        name = f"event-images/{key}-{variant['width']}.webp"
        if (settings.BASE_DIR / "static" / name).is_file():
            available.append((variant["width"], static(name)))
    if available:
        available.sort()
        result = {"small": available[0][1], "full": available[-1][1], "srcset": ", ".join(f"{src} {width}w" for width, src in available)}
    return result
