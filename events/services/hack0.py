"""Find leads on hack0 and verify them against the organizer's announcement."""

import re
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from django.db.models import Q
from django.utils.text import slugify

from events.models import Community, Event, Source
from events.services.extractors import extract
from events.services.http import FetchBlocked, PublicFetcher
from events.services.ingestion import is_excluded_title
from events.services.leads import rejection_reason
from events.services.official import official_event
from events.topics import classify

HOST = "hack0.dev"
LISTING_URL = f"https://{HOST}/eventos?pais=pe"
EVENT_PAGE = re.compile(r"^/eventos/[a-z0-9][a-z0-9-]*$")
FETCH_ERRORS = (FetchBlocked, requests.RequestException)


def listing_links(html):
    """Absolute, de-duplicated event page URLs found in a hack0 listing."""
    links = {}
    for anchor in BeautifulSoup(html, "html.parser").select("a[href]"):
        parts = urlsplit(urljoin(LISTING_URL, anchor["href"]))
        if parts.hostname == HOST and EVENT_PAGE.match(parts.path):
            links[f"https://{HOST}{parts.path}"] = None
    return list(links)


def row(ficha, resultado, motivo="", item=None, official_url="", existing=None):
    return {
        "ficha": ficha,
        "oficial": official_url,
        "inscripcion": item.url if item else "",
        "titulo": item.title if item else "",
        "comunidad": item.organizer if item else "",
        "fecha": item.start_date.isoformat() if item else "",
        "ciudad": item.city if item else "",
        "temas": item.topics if item else [],
        "resultado": resultado,
        "motivo": motivo,
        "item": item,
        "existing": existing,
    }


def review(fetcher, links, make_fetcher=PublicFetcher):
    rows = []
    official_fetchers = {}
    for link in links:
        try:
            listing_page = fetcher.get(link)
        except FETCH_ERRORS as error:
            rows.append(row(link, "error", str(error)[:180]))
            continue
        hints, _ = extract(listing_page.text, listing_page.url)
        official_url = hints[0].url if hints else ""
        parts = urlsplit(official_url)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.hostname
            or parts.hostname.removeprefix("www.") == HOST
        ):
            rows.append(row(link, "pendiente", "Sin enlace a la convocatoria oficial"))
            continue
        if parts.hostname not in official_fetchers:
            official_fetchers[parts.hostname] = make_fetcher({parts.hostname})
        try:
            original = official_fetchers[parts.hostname].get(official_url)
        except FETCH_ERRORS as error:
            rows.append(
                row(link, "pendiente", str(error)[:180], official_url=official_url)
            )
            continue
        item = official_event(original.text, original.url)
        if not item:
            rows.append(
                row(
                    link,
                    "pendiente",
                    "Ficha oficial sin un evento fechable e inequívoco",
                    official_url=original.url,
                )
            )
            continue

        existing = (
            Event.objects.filter(
                Q(registration_url__in=[official_url, item.url])
                | Q(evidence__url=item.url),
                superseded_by__isnull=True,
            )
            .order_by("-start_date", "pk")
            .first()
        )
        # A recurring event can reuse its registration page. Keep the older
        # archive entry when the organizer announces a different edition.
        if existing and abs((existing.start_date - item.start_date).days) > 60:
            existing = None
        item.topics = classify(f"{item.title} {item.description}")
        source = Source.objects.filter(community__name__iexact=item.organizer).first()
        reason = rejection_reason(item, item.url, source=source)
        if is_excluded_title(item.title):
            reason = "Tema fuera del catálogo tecnológico"
        if reason:
            rows.append(row(link, "descartado", reason, item, original.url))
        else:
            rows.append(
                row(
                    link,
                    "existente" if existing else "nuevo",
                    item=item,
                    official_url=original.url,
                    existing=existing,
                )
            )
    return rows


def organizer_community(name):
    name = name.strip()[:240]
    found = Community.objects.filter(name__iexact=name).first()
    if found:
        return found
    base = slugify(name)[:200] or "comunidad"
    slug, number = base, 2
    while Community.objects.filter(slug=slug).exists():
        slug, number = f"{base}-{number}", number + 1
    return Community.objects.get_or_create(name=name, defaults={"slug": slug})[0]


def official_source(url, community):
    return Source.objects.get_or_create(
        url=url,
        defaults={
            "community": community,
            "name": community.name,
            "adapter": "jsonld",
            "enabled": False,
        },
    )[0]
