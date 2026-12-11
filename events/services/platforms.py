"""Public calendar adapters. Dates come from explicit metadata, never today's year."""

import json
import re
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

from events.kinds import classify_kind
from events.locations import normalize_city, plain
from events.services.extractors import Candidate, clean, timestamp
from events.services.http import FetchBlocked
from events.services.images import image_url

LUMA_HOSTS = {"luma.com", "www.luma.com", "lu.ma"}
# Luma's `location_type` for events held remotely; "offline" is in person.
LUMA_ONLINE = {
    "zoom": "Zoom",
    "meet": "Google Meet",
    "youtube": "YouTube",
    "teams": "Microsoft Teams",
    "twitch": "Twitch",
    "livestream": "transmisión en vivo",
    "online": "en línea",
    "virtual": "en línea",
}


def luma_data(soup):
    """The public event data embedded in a Luma page, or None."""
    node = soup.select_one("script#__NEXT_DATA__")
    if not node:
        return None
    try:
        data = json.loads(node.string or node.get_text())["props"]["pageProps"][
            "initialData"
        ]["data"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("event"), dict):
        return None
    return data


def is_luma_url(url):
    parts = urlsplit(url or "")
    return parts.hostname in LUMA_HOSTS and bool(parts.path.strip("/"))


def luma_location(html):
    """Where Luma says the event is held: online (with platform), onsite or unknown."""
    data = luma_data(BeautifulSoup(html, "html.parser"))
    if not data:
        return {"kind": "unknown"}
    event = data["event"]
    kind = str(event.get("location_type") or "").lower()
    if kind == "offline":
        geo = event.get("geo_address_info") or {}
        address = clean(geo.get("address") or "")
        return {
            "kind": "onsite",
            "platform": "",
            "city": normalize_city(clean(geo.get("city") or ""), address),
            "address": address,
        }
    if kind in LUMA_ONLINE:
        return {
            "kind": "online",
            "platform": LUMA_ONLINE[kind],
            "city": "",
            "address": "",
        }
    return {"kind": "unknown", "platform": kind}


def fetch_luma_location(fetcher, url):
    """Read a Luma page; a failure is reported, never raised."""
    try:
        response = fetcher.get(url)
    except (FetchBlocked, requests.RequestException) as error:
        return {"kind": "error", "error": f"{type(error).__name__}: {str(error)[:120]}"}
    return luma_location(response.text)


def luma_details(soup, items):
    """Use only public host and registration fields, never attendee information."""
    data = luma_data(soup)
    if not data:
        return
    for item in items:
        if item.title != clean(data["event"].get("name")):
            continue
        availability = data.get("registration_availability")
        if availability == "waitlist" or data.get("waitlist_active") is True:
            item.registration = "waitlist"
        elif availability == "sold-out" or data.get("sold_out") is True:
            item.registration = "soldout"
        elif availability in ("open", "closed"):
            item.registration = availability
        hosts = list(
            dict.fromkeys(
                clean(h.get("name"))
                for h in data.get("hosts", [])
                if isinstance(h, dict) and h.get("name")
            )
        )
        if hosts:
            item.organizer = ", ".join(hosts)[:400]
        tickets = data.get("ticket_info") or {}
        if tickets.get("require_approval"):
            item.requirements = "La inscripción requiere aprobación del organizador."


def next_collections(soup, field_name):
    decoder = json.JSONDecoder()
    for script in soup.select("script"):
        text = script.get_text()
        if "self.__next_f.push" not in text:
            continue
        try:
            stream = json.loads(text[text.index("(") + 1 : text.rfind(")")])[1]
        except (ValueError, IndexError, TypeError):
            continue
        if not isinstance(stream, str):
            continue
        for match in re.finditer('"' + re.escape(field_name) + '":', stream):
            try:
                rows, _ = decoder.raw_decode(stream[match.end() :].lstrip())
            except ValueError:
                continue
            if isinstance(rows, list):
                yield from (row for row in rows if isinstance(row, dict))


def peruanos_events(text, url):
    try:
        rows = json.loads(text)
    except ValueError:
        return
    if not isinstance(rows, list):
        return
    for row in rows:
        day, _ = timestamp(row.get("date"))
        if not day or not row.get("title") or not row.get("registration_url"):
            continue
        at = None
        if re.fullmatch(r"\d{2}:\d{2}", str(row.get("time", ""))):
            _, at = timestamp(day.isoformat() + "T" + row["time"] + ":00-05:00")
        kind = classify_kind(row["title"], " ".join(row.get("tags", [])))
        yield Candidate(
            clean(row["title"]),
            day,
            row["registration_url"],
            starts_at=at,
            description=clean(row.get("description", "")),
            organizer=clean(row.get("organizer", "")),
            city=clean(row.get("city", "")),
            location=clean(row.get("location", "")),
            mode={
                "presencial": "onsite",
                "virtual": "online",
                "online": "online",
                "hibrido": "hybrid",
            }.get(plain(row.get("type", "")), "unknown"),
            kind=kind,
            image_url=image_url(row.get("image_url"), url),
            notes="Convocatoria incluida en la API pública de Peruanos.dev. Confirmar los detalles con el organizador.",
        )


def eventos_en_lima(soup, url):
    for row in next_collections(soup, "initialEvents"):
        day, at = timestamp(row.get("start_at"))
        end, end_at = timestamp(row.get("end_at"))
        if not day or not row.get("title") or not row.get("source_url"):
            continue
        # This agenda includes sports and cultural activities outside Venti's scope.
        from events.topics import classify

        text = " ".join(
            str(row.get(k, "")) for k in ("title", "description", "category")
        )
        if not classify(text) and row.get("category") not in (
            "AI",
            "Product",
            "Cybersecurity",
            "Startups",
            "Innovación",
        ):
            continue
        mode = {
            "virtual": "online",
            "online": "online",
            "presencial": "onsite",
            "hibrido": "hybrid",
        }.get(plain(row.get("format", "")), "unknown")
        price = {
            "gratis": "free",
            "gratuito": "free",
            "pago": "paid",
            "pagado": "paid",
        }.get(plain(row.get("price_type", "")), "unknown")
        yield Candidate(
            clean(row["title"]),
            day,
            row["source_url"],
            starts_at=at,
            end_date=end,
            ends_at=end_at,
            description=clean(row.get("description", "")),
            organizer=clean(row.get("organizer_name", "")),
            city=clean(row.get("city", "")),
            location="En línea"
            if mode == "online"
            else clean(row.get("address") or row.get("venue_name", "")),
            mode=mode,
            price=price,
            price_amount=str(row["price_amount"])
            if row.get("price_amount") is not None
            else "",
            price_currency=row.get("currency") or "",
            kind=classify_kind(row["title"], row.get("subcategory", "")),
            image_url=image_url(row.get("image_url"), url),
            notes="Convocatoria recopilada de Eventos En Lima. Horario convertido a America/Lima desde la fecha publicada.",
        )
