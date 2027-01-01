"""Browser controls shared by Django and the static Cloudflare Pages export."""

from urllib.parse import urlsplit

from events.services.public_schema import public_link


def browser_headers(*, pages=False, analytics=False, images=()):
    scripts = ["'self'"]
    connections = ["'self'"]
    image_sources = ["'self'", "data:"]
    if pages:
        scripts.append("https://static.cloudflareinsights.com")
        connections.append("https://cloudflareinsights.com")
        hosts = {urlsplit(url).hostname for url in images if public_link(url)}
        image_sources.extend(f"https://{host}" for host in sorted(hosts))
    else:
        # The editorial preview can show new images before the next export.
        image_sources.append("https:")
    if analytics:
        tag = "https://www.googletagmanager.com"
        scripts.append(tag)
        connections.extend(
            [tag, "https://*.google-analytics.com", "https://*.google.com"]
        )
        image_sources.extend([tag, "https://*.google-analytics.com"])
    policy = "; ".join(
        [
            "default-src 'none'",
            "script-src " + " ".join(scripts),
            "script-src-attr 'none'",
            "style-src 'self'",
            "img-src " + " ".join(image_sources),
            "font-src 'self'",
            "connect-src " + " ".join(connections),
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'self'",
            "frame-ancestors 'none'",
            "frame-src 'none'",
        ]
    )
    headers = {
        "Content-Security-Policy": policy,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    }
    if pages:
        # Only the HTTPS production host. Never extend this to subdomains or localhost.
        headers["Strict-Transport-Security"] = "max-age=31536000"
    return headers


def pages_headers(catalogue, analytics):
    headers = browser_headers(
        pages=True,
        analytics=analytics,
        images=(event["display"]["image"] for event in catalogue["events"]),
    )
    lines = [f"  {name}: {value}" for name, value in headers.items()]
    if any(len(line.encode()) > 2000 or "\n" in line or "\r" in line for line in lines):
        raise ValueError(
            "Cabecera incompatible con Pages. Revisa los dominios de imágenes."
        )
    # Pages combines duplicate headers. Avoid two max-age values on the same route.
    rules = ["/*", *lines, "/static/*", "  Cache-Control: public, max-age=3600"]
    for path in ("/", "/eventos/*", "/guardados/*", "/eventos.json", "/busqueda.json"):
        rules.extend([path, "  Cache-Control: public, max-age=0, must-revalidate"])
    return "\n".join(rules) + "\n"
