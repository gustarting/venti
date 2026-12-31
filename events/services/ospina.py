"""Discover Peruvian events in Andrés Ospina's full catalogue, then verify originals."""

import json
import re
from datetime import timedelta
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from events.locations import normalize_city, plain
from events.models import Event
from events.services.discovery import canonical_url, is_event_detail, remember_link
from events.services.duplicates import similar_titles
from events.services.extractors import Candidate, jsonld
from events.services.hack0 import official_source, organizer_community
from events.services.http import FetchBlocked, PublicFetcher
from events.services.ingestion import ingest, is_excluded_title, normalize
from events.services.leads import host_of
from events.services.official import official_event
from events.services.progressive import explicit_dates

HOST = "andresospina.co"
LISTING = "https://andresospina.co/eventos-ia/?pais=Per%C3%BA"
NETWORK_ERRORS = (FetchBlocked, requests.RequestException)
INVALID_PAGE = (ValueError, KeyError, TypeError, IndexError, AttributeError)


def peru_cards(fetcher):
    # The initial HTML is an unfiltered international selection. The button
    # reveals more rows from the same published data file, without pagination.
    soup = BeautifulSoup(fetcher.get(LISTING).text, "html.parser")
    grid = soup.select_one("[data-events-endpoint]")
    if not grid:
        raise ValueError("No se encontró el índice completo del directorio")
    endpoint = urljoin(LISTING, grid["data-events-endpoint"])
    if host_of(endpoint) != HOST:
        raise ValueError("Origen inesperado del índice")
    data = json.loads(fetcher.get(endpoint).text)
    if data.get("v") != 2 or not isinstance(data["items"], list):
        raise ValueError("Formato de índice desconocido")
    cities = data["cities"]
    cards = {}
    for row in data["items"]:
        slug, title, city_id = row[:3]
        if not isinstance(city_id, int) or not 0 <= city_id < len(cities):
            raise ValueError("Ciudad desconocida en el índice")
        _, city, country = cities[city_id][:3]
        if plain(country).strip() not in {"peru", "pe"}:
            continue
        if not re.fullmatch(r"[a-z0-9_-]+", slug, re.IGNORECASE):
            raise ValueError("Identificador inesperado en el directorio")
        url = urljoin(LISTING, f"/eventos-ia/evento/{slug}/")
        cards[url] = (title, normalize_city(city))
    return cards


def card_details(page, city):
    soup = BeautifulSoup(page.text, "html.parser")
    hint = next(jsonld(soup, page.url), None)
    if hint and hint.country and plain(hint.country) not in {"peru", "pe", "per"}:
        raise ValueError("La ficha indica otro país")
    link = next(
        (
            a["href"]
            for a in soup.select("a[href]")
            if "sitio oficial" in a.get_text(" ", strip=True).lower()
        ),
        hint.url if hint else "",
    )
    direct = canonical_url(urljoin(page.url, link))
    if not direct or host_of(direct) == HOST:
        raise ValueError("Falta el enlace oficial externo")
    if hint and hint.city and normalize_city(hint.city) != city:
        raise ValueError("La ciudad del índice y la ficha no coinciden")
    return hint, direct


def url_key(url):
    parsed = urlsplit(canonical_url(url))
    return host_of(url), parsed.path.rstrip("/"), parsed.query


def linked_event(url, city, day, title):
    # A single conference may have several local hubs or recurring editions.
    key = url_key(url)
    options = (
        Event.objects.filter(
            Q(registration_url__icontains=key[0]) | Q(evidence__url__icontains=key[0]),
            superseded_by=None,
        )
        .distinct()
        .prefetch_related("evidence")
    )
    matches = []
    for event in options:
        if event.city and normalize_city(event.city) != city:
            continue
        links = [event.registration_url, *(e.url for e in event.evidence.all())]
        if not any(url_key(link) == key for link in links):
            continue
        if not is_event_detail(url) and not similar_titles(title, event.title):
            continue
        if day and abs(event.start_date - day) > timedelta(days=90):
            continue
        if event.start_date == day:
            return event
        matches.append(event)
    return matches[0] if len(matches) == 1 else None


def confirmed_text_event(page, hint, city):
    """Accept only an explicit, unambiguous schedule on a matching event page."""
    if not hint:
        return None
    soup = BeautifulSoup(page.text, "html.parser")
    text = " ".join(soup.stripped_strings)
    words = {w for w in normalize(hint.title).split() if len(w) > 3 and not w.isdigit()}
    if not words.intersection(normalize(text).split()):
        return None
    dates = explicit_dates(text)
    start, end = hint.start_date, hint.end_date or hint.start_date
    if not dates:
        # Some international hosts use English dates for their Peruvian hubs.
        month = [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ][start.month - 1]
        span = str(start.day)
        if end != start and start.month == end.month and start.year == end.year:
            span += rf"\s*[-–]\s*{end.day}"
        if (
            end.month == start.month
            and end.year == start.year
            and plain(city) in plain(text)
            and re.search(rf"\b{month} {span},? {start.year}\b", text, re.IGNORECASE)
        ):
            dates = [start, end] if end != start else [start]
    if dates != ([start, end] if end != start else [start]):
        return None
    # Prices, availability and hours advertised by the directory may be stale.
    return Candidate(
        hint.title,
        start,
        page.url,
        end_date=end,
        organizer=hint.organizer,
        city=city,
        mode=hint.mode,
        location=hint.location,
        extraction_method="official_text",
    )


def verify(page, hint, city):
    item = official_event(page.text, page.url) or confirmed_text_event(page, hint, city)
    if not item:
        raise ValueError("Sin fecha inequívoca en la página oficial")
    if item.country and plain(item.country) not in {"pe", "peru", "per"}:
        raise ValueError("Convocatoria fuera de Perú")
    if item.city and normalize_city(item.city, item.location) != city:
        raise ValueError("La sede oficial no coincide con el directorio")
    if item.status != "announced" or is_excluded_title(item.title):
        raise ValueError("Convocatoria no vigente o excluida")
    if (item.end_date or item.start_date) < timezone.localdate():
        raise ValueError("Fecha oficial pasada")
    if item.end_date and item.end_date < item.start_date:
        raise ValueError("Rango de fechas incorrecto")
    item.city = city
    if hint and not item.organizer:
        item.organizer = hint.organizer
    if not item.organizer:
        raise ValueError("Organizador por confirmar")
    return item


@transaction.atomic
def record(item, existing, apply):
    # Also catch announcements already imported from other calendars.
    if not existing:
        for event in Event.objects.filter(
            city=item.city, start_date=item.start_date, superseded_by=None
        ):
            if normalize(event.title) == normalize(item.title) or (
                event.starts_at
                and event.starts_at == item.starts_at
                and similar_titles(event.title, item.title)
            ):
                existing = event
                break
    if existing:
        if not existing.is_published or existing.status in {"postponed", "cancelled"}:
            raise ValueError("Ficha retirada o en revisión")
        if not apply:
            return "existente"
        # Preserve curated details, the registration target, slug and reminders.
        proof = item.url
        source = official_source(proof, existing.community)
        dates = Candidate(
            existing.title,
            item.start_date,
            existing.registration_url,
            starts_at=item.starts_at,
            end_date=item.end_date,
            ends_at=item.ends_at,
            city=existing.city,
            kind=existing.kind,
            status=existing.status,
            extraction_method=item.extraction_method,
        )
        topics = list(existing.topics.values_list("pk", flat=True))
        ingest(dates, source, live=True, existing_event=existing, evidence_url=proof)
        existing.topics.set(topics)
        return "existente"
    if not apply:
        return "nuevo"
    source = official_source(item.url, organizer_community(item.organizer))
    _, created = ingest(item, source, live=True, evidence_url=item.url)
    return "nuevo" if created else "existente"


def review_card(fetcher, row, apply):
    city = row["ciudad"]
    hint, direct = card_details(fetcher.get(row["ficha"]), city)
    row["oficial"] = direct
    existing = linked_event(
        direct, city, hint.start_date if hint else None, row["titulo"]
    )
    try:
        page = PublicFetcher({urlsplit(direct).hostname}).get(direct)
    except NETWORK_ERRORS:
        # A previously reviewed event may already link to the organizer's site.
        if not existing or url_key(existing.registration_url) == url_key(direct):
            raise
        url = existing.registration_url
        page = PublicFetcher({urlsplit(url).hostname}).get(url)
    row["oficial"] = page.url
    item = verify(page, hint, city)
    row["fecha"] = item.start_date.isoformat()
    row["fin"] = item.end_date.isoformat() if item.end_date else None
    if not existing or item.start_date != existing.start_date:
        existing = linked_event(item.url, city, item.start_date, item.title) or existing
    row["resultado"] = record(item, existing, apply)


def scan(*, apply=False, progress=None):
    result = {
        "checked": 0,
        "created": 0,
        "updated": 0,
        "pending": 0,
        "errors": 0,
        "events": [],
    }
    fetcher = PublicFetcher({HOST})
    try:
        cards = peru_cards(fetcher)
    except NETWORK_ERRORS + INVALID_PAGE as exc:
        result.update(errors=1, error=str(exc)[:200])
        if progress:
            progress(f"Andrés Ospina: {result['error']}")
        return result
    for n, (url, (title, city)) in enumerate(cards.items(), 1):
        row = {"ficha": url, "titulo": title, "ciudad": city, "resultado": "pendiente"}
        try:
            review_card(fetcher, row, apply)
        except NETWORK_ERRORS + INVALID_PAGE as exc:
            row["motivo"] = str(exc)[:200]
            result["errors"] += int(isinstance(exc, NETWORK_ERRORS))
        if apply:
            lead = remember_link(
                url,
                title,
                {"url": LISTING, "oficial": row.get("oficial", "")},
                kind="event",
            )
            lead.state = "review" if row["resultado"] == "pendiente" else "accepted"
            lead.last_checked = timezone.now()
            lead.review_reason = row.get("motivo", "")
            lead.save(update_fields=["state", "last_checked", "review_reason"])
        result["events"].append(row)
        result["checked"] += 1
        result[
            {"nuevo": "created", "existente": "updated", "pendiente": "pending"}[
                row["resultado"]
            ]
        ] += 1
        if progress:
            progress(
                f"Andrés Ospina {n}/{len(cards)} [{row['resultado']}] {title} · {row.get('motivo', row.get('fecha'))}"
            )
    return result
