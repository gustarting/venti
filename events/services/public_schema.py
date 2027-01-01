"""Public snapshot fields and links. Also checked before commit without Django."""

import ipaddress
import re
from urllib.parse import parse_qsl, unquote_plus, urlsplit

TOPIC_FIELDS = ("id", "name", "slug", "order")
COMMUNITY_FIELDS = ("id", "name", "slug")
SOURCE_FIELDS = ("id", "name", "url", "community_id")
EVENT_FIELDS = (
    "id",
    "slug",
    "community_id",
    "title",
    "organizer",
    "description",
    "start_date",
    "end_date",
    "starts_at",
    "ends_at",
    "timezone_name",
    "image_url",
    "location",
    "city",
    "mode",
    "status",
    "registration",
    "registration_url",
    "registration_deadline",
    "published_date",
    "audience",
    "price",
    "price_amount",
    "price_currency",
    "price_note",
    "kind",
    "level",
    "language",
    "format",
    "requirements",
    "notes",
    "verified_at",
)
EVIDENCE_FIELDS = ("event_id", "source_id", "url", "checked_at", "live")
SPONSOR_FIELDS = ("event_id", "name", "url", "evidence_url")
SECTIONS = {
    "topics": TOPIC_FIELDS,
    "communities": COMMUNITY_FIELDS,
    "sources": SOURCE_FIELDS,
    "events": (*EVENT_FIELDS, "topics"),
    "evidence": EVIDENCE_FIELDS,
    "sponsors": SPONSOR_FIELDS,
    "aliases": ("id", "slug", "target"),
}

LINK_FIELDS = {
    "sources": ("url",),
    "events": ("registration_url", "image_url"),
    "evidence": ("url",),
    "sponsors": ("url", "evidence_url"),
}
PRIVATE_PARAMS = {
    "access_token",
    "refresh_token",
    "id_token",
    "token",
    "password",
    "passwd",
    "api_key",
    "apikey",
    "client_secret",
    "sessionid",
    "x_amz_signature",
    "x_goog_signature",
}


def is_luma(host):
    return (host or "").removeprefix("www.") in {"luma.com", "lu.ma"}


def clean_link(value):
    """Keep query encoding and parameter order when removing Luma's tk value."""
    parts = urlsplit(value)
    if parts.query and is_luma(parts.hostname):
        query = "&".join(
            part
            for part in parts.query.split("&")
            if unquote_plus(part.partition("=")[0]).lower() != "tk"
        )
        if query != parts.query:
            return parts._replace(query=query).geturl()
    return value


def remove_luma_tracking(data):
    """Edit the projected dictionaries only, leaving original evidence intact."""
    for section, fields in LINK_FIELDS.items():
        for row in data[section]:
            for field in fields:
                if row[field]:
                    row[field] = clean_link(row[field])


def public_link(value):
    """Check syntax without making network requests or logging potentially private URLs."""
    if not isinstance(value, str) or re.search(r"[\s\x00-\x1f\x7f\\]", value):
        return False
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").rstrip(".")
        if (
            parts.scheme != "https"
            or not host
            or parts.username is not None
            or parts.port not in (None, 443)
        ):
            return False
    except ValueError:
        return False
    try:
        if not ipaddress.ip_address(host).is_global:
            return False
    except ValueError:
        if (
            "." not in host
            or host.endswith((".internal", ".local", ".localhost"))
            or not re.fullmatch(r"[\w.-]+", host)
            or host.split(".")[-1].isdigit()
        ):
            return False
    for params in (parts.query, parts.fragment, parts.fragment.partition("?")[2]):
        for name, _ in parse_qsl(params, keep_blank_values=True):
            key = name.casefold().replace("-", "_")
            if key in PRIVATE_PARAMS or (is_luma(host) and key == "tk"):
                return False
    return True


def public_href(value):
    """Do not render unapproved links in the editorial preview or calendar."""
    if not isinstance(value, str) or not value:
        return ""
    try:
        link = clean_link(value)
    except ValueError:
        return ""
    return link if public_link(link) else ""


def validate_public_fields(data):
    expected = {"kind", "version", "generated_at", "last_scan_at", *SECTIONS}
    if (
        not isinstance(data, dict)
        or set(data) != expected
        or data.get("kind") != "venti-public-snapshot"
        or data.get("version") != 1
    ):
        raise ValueError("El archivo no es una exportación pública de Venti versión 1.")
    for name, fields in SECTIONS.items():
        rows = data[name]
        if not isinstance(rows, list):
            raise TypeError(f"La sección {name} debe ser una lista.")
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) != set(fields):
                raise ValueError(f"Campos no permitidos o incompletos en {name}.")
            for key, value in row.items():
                if name == "events" and key == "topics":
                    if not isinstance(value, list) or not all(
                        type(pk) is int for pk in value
                    ):
                        raise ValueError("Identificadores de temas no válidos.")
                elif isinstance(value, (list, dict)):
                    raise ValueError(
                        f"Datos anidados no permitidos en {name}[{index}].{key}."
                    )
            for field in LINK_FIELDS.get(name, ()):
                if row[field] == "" and (
                    name == "events" or (name == "sponsors" and field == "url")
                ):
                    continue
                if not public_link(row[field]):
                    raise ValueError(
                        f"Enlace público no válido en {name}[{index}].{field}."
                    )
