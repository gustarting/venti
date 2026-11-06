"""Adapters extract explicitly dated event metadata. No year/time is guessed."""

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from dateutil.parser import isoparse

from events.locations import normalize_city
from events.services.images import image_url, page_image


@dataclass
class Candidate:
    title: str
    start_date: date
    url: str
    starts_at: datetime | None = None
    end_date: date | None = None
    ends_at: datetime | None = None
    description: str = ""
    organizer: str = ""
    location: str = ""
    city: str = ""
    mode: str = "unknown"
    registration: str = "unknown"
    price: str = "unknown"
    format: str = ""
    status: str = "announced"
    sponsors: list = field(default_factory=list)
    registration_deadline: datetime | None = None
    price_amount: str = ""
    price_currency: str = ""
    price_note: str = ""
    kind: str = ""
    requirements: str = ""
    notes: str = ""
    topics: list = field(default_factory=list)
    image_url: str = ""
    published_date: date | None = None
    audience: str = ""
    original_text: str = ""
    field_evidence: dict = field(default_factory=dict)
    extraction_method: str = "structured"
    relationships: list = field(default_factory=list)
    country: str = ""

    def payload(self):
        return {
            k: (v.isoformat() if isinstance(v, (date, datetime)) else v)
            for k, v in asdict(self).items()
        }


def clean(value):
    return BeautifulSoup(str(value or ""), "html.parser").get_text(" ", strip=True)


def timestamp(raw):
    if not isinstance(raw, str) or not re.match(r"^\d{4}-\d{2}-\d{2}", raw):
        return None, None
    try:
        parsed = isoparse(raw)
        if len(raw) == 10:
            return parsed.date(), None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=ZoneInfo("America/Lima"))
        return parsed.astimezone(ZoneInfo("America/Lima")).date(), parsed
    except (ValueError, TypeError):
        return None, None


def walk(value):
    if isinstance(value, dict):
        yield value
        for v in value.values():
            yield from walk(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk(v)


def address(location):
    if isinstance(location, list):
        location = location[0] if location else {}
    if not isinstance(location, dict):
        return clean(location), "", "unknown"
    addr = location.get("address", {})
    if isinstance(addr, dict):
        city = clean(addr.get("addressLocality", ""))
        text = ", ".join(
            clean(addr.get(k, ""))
            for k in ["streetAddress", "addressLocality", "addressRegion"]
            if addr.get(k)
        )
    else:
        city = ""
        text = clean(addr)
    mode = (
        "online"
        if location.get("@type") == "VirtualLocation"
        else "onsite"
        if text
        else "unknown"
    )
    return clean(location.get("name", "")) + (" · " + text if text else ""), city, mode


def address_country(location):
    if isinstance(location, list):
        location = next(
            (
                v
                for v in location
                if isinstance(v, dict) and v.get("@type") != "VirtualLocation"
            ),
            {},
        )
    addr = location.get("address", {}) if isinstance(location, dict) else {}
    country = addr.get("addressCountry", "") if isinstance(addr, dict) else ""
    return clean(country.get("name", "") if isinstance(country, dict) else country)


def jsonld(soup, url):
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            values = json.loads(script.string or script.get_text())
        except (json.JSONDecodeError, TypeError):
            continue
        for obj in walk(values):
            kinds = obj.get("@type", [])
            kinds = [kinds] if isinstance(kinds, str) else kinds
            if not any(
                k
                in [
                    "Event",
                    "BusinessEvent",
                    "EducationEvent",
                    "Conference",
                    "Hackathon",
                    "Festival",
                    "ExhibitionEvent",
                ]
                for k in kinds
            ):
                continue
            day, at = timestamp(obj.get("startDate"))
            end, end_at = timestamp(obj.get("endDate"))
            if not day or not obj.get("name"):
                continue
            loc, city, mode = address(obj.get("location", {}))
            venue_quote = ""
            if not city:
                # Some organizers hide the street address but explicitly publish
                # a city in a labelled venue field. Never geolocate from timezone.
                description = BeautifulSoup(
                    str(obj.get("description", "")), "html.parser"
                ).get_text("\n", strip=True)
                venue = re.search(
                    r"(?:ubicaci[oó]n|lugar|sede)\s*:\s*([^\n]{3,250})",
                    description,
                    re.I,
                )
                if venue:
                    public_city = normalize_city("", venue[1])
                    if public_city:
                        city, venue_quote = public_city, venue.group()
                        if not loc or "register" in loc.lower():
                            loc = venue[1].strip()
            attendance = str(obj.get("eventAttendanceMode", ""))
            if "MixedEventAttendanceMode" in attendance:
                mode = "hybrid"
            elif "OnlineEventAttendanceMode" in attendance:
                mode = "online"
            elif "OfflineEventAttendanceMode" in attendance:
                mode = "onsite"
            organizer = obj.get("organizer", {})
            if isinstance(organizer, list):
                organizer = organizer[0] if organizer else {}
            offers = obj.get("offers", {})
            offers = offers[0] if isinstance(offers, list) and offers else offers
            offers = offers if isinstance(offers, dict) else {}
            published_price = offers.get("price")
            if published_price is None:
                published_price = offers.get("lowPrice")
            price = (
                "free"
                if str(published_price).strip() in ["0", "0.0", "0.00"]
                else "paid"
                if published_price is not None
                else "unknown"
            )
            availability = str(offers.get("availability", ""))
            registration = (
                "soldout"
                if "SoldOut" in availability
                else "open"
                if "InStock" in availability
                else "unknown"
            )
            _, deadline = timestamp(
                obj.get("registrationEnd") or obj.get("registration_deadline")
            )
            sponsors = obj.get("sponsor", [])
            sponsors = [sponsors] if isinstance(sponsors, dict) else sponsors
            registration_link = urljoin(
                url, str(offers.get("url") or obj.get("url") or url)
            )
            if "/dashboard/" in urlsplit(registration_link).path:
                registration_link = obj.get("url") or url
            yield Candidate(
                clean(obj["name"]),
                day,
                registration_link,
                at,
                end,
                end_at,
                clean(obj.get("description", ""))[:1200],
                clean(
                    organizer.get("name", "")
                    if isinstance(organizer, dict)
                    else organizer
                ),
                loc,
                city,
                mode,
                registration,
                price,
                status="cancelled"
                if "EventCancelled" in str(obj.get("eventStatus", ""))
                else "postponed"
                if "EventPostponed" in str(obj.get("eventStatus", ""))
                else "announced",
                sponsors=[
                    {"name": clean(s.get("name", "")), "url": s.get("url", "")}
                    for s in sponsors
                    if isinstance(s, dict) and s.get("name")
                ],
                registration_deadline=deadline,
                price_amount=str(published_price)
                if published_price is not None
                else "",
                price_currency=clean(offers.get("priceCurrency", "")).upper(),
                price_note="Tarifa desde; consulta las opciones y cargos en la fuente."
                if "lowPrice" in offers
                and str(offers.get("highPrice", offers["lowPrice"]))
                != str(offers["lowPrice"])
                else "",
                format=clean(obj.get("eventType", kinds[0] if kinds else "")),
                image_url=image_url(obj.get("image"), url),
                published_date=timestamp(obj.get("datePublished"))[0],
                audience=clean(obj.get("audience", {}).get("audienceType", ""))
                if isinstance(obj.get("audience"), dict)
                else clean(obj.get("audience", "")),
                field_evidence={
                    "city": venue_quote,
                    "registration_url": str(offers.get("url") or "")
                    if registration_link != url
                    else "",
                    "start_date": str(obj.get("startDate")),
                    "registration_deadline": str(
                        obj.get("registrationEnd")
                        or obj.get("registration_deadline")
                        or ""
                    ),
                    "status": str(obj.get("eventStatus") or ""),
                },
                country=address_country(obj.get("location", {})),
            )


def bevy(soup, url):
    script = soup.select_one("#__NEXT_DATA__")
    if not script:
        return
    try:
        page = json.loads(script.get_text()).get("props", {}).get("pageProps", {})
    except (ValueError, TypeError):
        return
    prerender = page.get("prerenderData", {})
    chapter = page.get("chapterData", {})
    for obj in prerender.get("upcomingEvents", {}).get("results", []):
        day, at = timestamp(obj.get("start_date"))
        if day:
            description = clean(obj.get("description", ""))
            conflict = ""
            stated = re.search(
                r"fecha\s*:\s*[^0-9]{0,30}(\d{1,2})\s+de\s+(\w+)\s+(?:del?\s+)?(20\d{2})",
                description,
                re.I,
            )
            if stated:
                months = {
                    "enero": 1,
                    "febrero": 2,
                    "marzo": 3,
                    "abril": 4,
                    "mayo": 5,
                    "junio": 6,
                    "julio": 7,
                    "agosto": 8,
                    "septiembre": 9,
                    "setiembre": 9,
                    "octubre": 10,
                    "noviembre": 11,
                    "diciembre": 12,
                }
                try:
                    announced = date(
                        int(stated[3]), months[stated[2].lower()], int(stated[1])
                    )
                    if announced != day:
                        conflict = f"La ficha indica {day.isoformat()}; el texto del organizador indica {announced.isoformat()}. Reconfirmar fecha y hora."
                except (ValueError, KeyError):
                    pass
            yield Candidate(
                clean(obj["title"]),
                day,
                obj.get("url", url),
                at,
                description=clean(obj.get("description", ""))[:1200],
                organizer=clean(chapter.get("title") or chapter.get("name") or ""),
                location=clean(chapter.get("chapter_location", "")),
                city=clean(chapter.get("city", "")),
                price="free"
                if any(
                    word in obj.get("event_type_title", "").lower()
                    for word in ("gratuito", "free registration")
                )
                else "unknown",
                status="tentative" if conflict else "announced",
                notes=conflict,
                image_url=image_url(
                    obj.get("picture")
                    or obj.get("image")
                    or obj.get("cropped_picture_url"),
                    url,
                ),
                format="Conferencia"
                if "devfest" in obj["title"].lower()
                else "Encuentro",
            )
    # Event-detail pages and other Next.js platforms may contain explicit Event nodes.
    for obj in walk(page):
        if (
            obj.get("start_date")
            and obj.get("title")
            and (obj.get("url") or obj.get("event_url"))
        ):
            day, at = timestamp(obj["start_date"])
            if day:
                yield Candidate(
                    clean(obj["title"]),
                    day,
                    urljoin(url, obj.get("url") or obj["event_url"]),
                    at,
                    description=clean(obj.get("description", ""))[:1200],
                    location=clean(obj.get("venue_name", "")),
                    city=clean(obj.get("city", "")),
                    image_url=image_url(
                        obj.get("picture")
                        or obj.get("image")
                        or obj.get("cropped_picture_url"),
                        url,
                    ),
                )


def crafter(soup, url):
    for script in soup.select("script"):
        text = script.get_text()
        if "self.__next_f.push" not in text or "startAt" not in text:
            continue
        try:
            stream = json.loads(text[text.index("(") + 1 : text.rfind(")")])[1]
        except (ValueError, IndexError, TypeError):
            continue
        decoder = json.JSONDecoder()
        for match in re.finditer(r'\{"id":"evt-', stream):
            try:
                obj, _ = decoder.raw_decode(stream[match.start() :])
            except ValueError:
                continue
            day, at = timestamp(obj.get("startAt"))
            end, end_at = timestamp(obj.get("endAt"))
            if day and obj.get("title") and obj.get("url"):
                location = clean(obj.get("location", ""))
                city = normalize_city("", location + " " + obj["title"])
                mode = (
                    "online"
                    if re.search(r"zoom|online|virtual|meet\.google", location, re.I)
                    else "onsite"
                    if location
                    else "unknown"
                )
                title = clean(obj["title"])
                yield Candidate(
                    title,
                    day,
                    obj["url"],
                    at,
                    end,
                    end_at,
                    organizer=clean(obj.get("host", "")),
                    location=location,
                    city=city,
                    mode=mode,
                    image_url=image_url(
                        obj.get("image")
                        or obj.get("imageUrl")
                        or obj.get("coverImage"),
                        url,
                    ),
                    format="Hackathon"
                    if "hackathon" in title.lower()
                    else "Workshop"
                    if "taller" in title.lower()
                    else "Meetup",
                )


def takernal(soup, url):
    text = soup.get_text(" ", strip=True)
    m = re.search(r"(?:S[aá]bado\s+)?(\d{1,2}) de diciembre de (20\d{2})", text)
    if "choco-devs-2026" in url and m:
        day = date(int(m[2]), 12, int(m[1]))
        title = "Choco Devs " + m[2]
        yield Candidate(
            title,
            day,
            url,
            starts_at=datetime.combine(
                day, datetime.min.time().replace(hour=14), ZoneInfo("America/Lima")
            ),
            ends_at=datetime.combine(
                day, datetime.min.time().replace(hour=20), ZoneInfo("America/Lima")
            ),
            organizer="Takernal Community y Club de Software Libre UTEC",
            location="UTEC · Jr. Medrano Silva 165, Barranco",
            city="Lima",
            mode="onsite",
            format="Encuentro de comunidades",
            status="tentative" if "Fecha tentativa" in text else "announced",
        )


def extract(html, url, adapter="jsonld"):
    soup = BeautifulSoup(html, "html.parser")
    if adapter == "peruanos":
        from events.services.platforms import peruanos_events

        items = list(peruanos_events(html, url))
    elif adapter == "eventosenlima":
        from events.services.platforms import eventos_en_lima

        items = list(eventos_en_lima(soup, url))
    elif adapter == "curated":
        from events.services.research import matching_curated_candidates

        items = list(matching_curated_candidates(soup, url))
    else:
        items = list(jsonld(soup, url))
    if (urlsplit(url).hostname or "").removeprefix("www.") == "we-educacion.com":
        from events.services.we_educacion import courses

        items += list(courses(soup, url))
    if (urlsplit(url).hostname or "").removeprefix("www.") in ("luma.com", "lu.ma"):
        from events.services.platforms import luma_details

        luma_details(soup, items)
    if adapter == "crafter":
        items += list(crafter(soup, url))
    if "gdg.community.dev" in url or adapter == "bevy":
        items += list(bevy(soup, url) or [])
    if adapter == "takernal":
        items += list(takernal(soup, url))
    if adapter == "techweek":
        items += list(techweek(soup, url))
    conflicts = {
        (item.title, item.start_date): item.notes
        for item in items
        if item.status == "tentative" and item.notes
    }
    for item in items:
        if (item.title, item.start_date) in conflicts:
            item.status = "tentative"
            item.notes = conflicts[(item.title, item.start_date)]
    unique = {}
    for item in items:
        parsed = urlsplit(item.url)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            continue
        key = (item.url, item.start_date, item.title, item.city)
        if key not in unique or len(item.description) > len(unique[key].description):
            if key in unique and not item.image_url:
                item.image_url = unique[key].image_url
            unique[key] = item
        elif item.image_url and not unique[key].image_url:
            unique[key].image_url = item.image_url
    # Open Graph is page-level: only attach it to a single event on its own page.
    identities = {(item.title, item.start_date) for item in unique.values()}
    if len(identities) == 1:
        for item in unique.values():
            if not item.image_url and item.url.rstrip("/") == url.rstrip("/"):
                item.image_url = page_image(soup, url)
    return list(unique.values()), soup


def techweek(soup, url):
    script = soup.find("script", attrs={"type": "__bundler/template"})
    if script:
        try:
            soup = BeautifulSoup(json.loads(script.get_text()), "html.parser")
        except ValueError:
            return
    title = soup.find("title")
    year = re.search(r"20\d{2}", title.get_text() if title else "")
    if not year:
        return
    # The desktop agenda explicitly maps its seven grid columns to published October dates.
    headers = [
        x
        for x in soup.select('div[style*="grid-template-columns: repeat(7"]')
        if "Lunes" in x.get_text() and "Domingo" in x.get_text()
    ]
    if not headers:
        return
    grid = headers[0]
    days = [
        int(m[1])
        for x in grid.find_all("div", recursive=False)
        if (
            m := re.search(
                r"(?:Lunes|Martes|Miércoles|Jueves|Viernes|Sábado|Domingo)\s+(\d+)",
                x.get_text(),
            )
        )
    ]
    if len(days) != 7:
        return
    for column in soup.select('div[style*="grid-column:"]'):
        number = re.search(r"grid-column:\s*(\d+)", column.get("style", ""))
        if not number or not 1 <= int(number[1]) <= 7:
            continue
        day = date(int(year[0]), 10, days[int(number[1]) - 1])
        for card in column.find_all("div", recursive=False):
            pieces = card.find_all("div", recursive=False)
            if len(pieces) < 3:
                continue
            hours = re.search(
                r"(\d{2}):(\d{2})\s*-\s*(\d{2}):(\d{2})", pieces[0].get_text()
            )
            if not hours:
                continue
            title = pieces[1].get_text(" ", strip=True).split("📍")[0].strip()
            loc = pieces[1].select_one("span")
            link = card.find("a", href=True)
            if not title:
                continue
            at = datetime.combine(
                day,
                datetime.min.time().replace(hour=int(hours[1]), minute=int(hours[2])),
                ZoneInfo("America/Lima"),
            )
            end_at = datetime.combine(
                day,
                datetime.min.time().replace(hour=int(hours[3]), minute=int(hours[4])),
                ZoneInfo("America/Lima"),
            )
            # A calendar link is a discovery entry point, not proof that registration is open.
            yield Candidate(
                title,
                day,
                urljoin(url, link["href"]) if link else url,
                at,
                ends_at=end_at,
                organizer=pieces[2].get_text(" ", strip=True),
                location=loc.get_text(" ", strip=True).replace("📍", "").strip()
                if loc
                else "Lima · sede por confirmar",
                city="Lima",
                mode="onsite",
                format="Conferencia / networking",
            )


def published_partners(soup, url):
    # Never infer partner identity from an unlabelled logo or an unrelated image.
    section = soup.select_one("#sponsors")
    if not section:
        return []
    partners = []
    for image in section.select("img[alt]"):
        label = image["alt"].strip()
        if not label.lower().startswith("logo de "):
            continue
        name = label[8:].strip()
        parent = image.find_parent("a", href=True)
        partners.append(
            {
                "name": name,
                "website": urljoin(url, parent["href"]) if parent else "",
                "evidence_url": url,
            }
        )
    return partners
