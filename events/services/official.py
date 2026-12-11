"""Read a single announcement published by its organizer."""

from urllib.parse import urlsplit

from events.services.discovery import canonical_url
from events.services.extractors import clean, extract
from events.services.modes import apply_luma
from events.services.platforms import is_luma_url, luma_data, luma_location


def official_event(html, url):
    items, soup = extract(html, url)
    distinct = {(item.title, item.start_date, item.starts_at): item for item in items}
    matching = [
        item
        for item in distinct.values()
        if canonical_url(item.url) == canonical_url(url)
    ]
    candidates = matching or list(distinct.values())
    if len(candidates) != 1:
        return None
    item = candidates[0]
    # The fetched permalink is a verified source. An offer may link to a
    # different page, such as an account dashboard or a general ticket shop.
    item.url = url
    if is_luma_url(url):
        data = luma_data(soup) or {}
        calendar = clean((data.get("calendar") or {}).get("name"))
        hosts = [
            clean(host["name"])
            for host in (data.get("hosts") or [])
            if isinstance(host, dict) and host.get("name")
        ]
        item.field_evidence["hosts"] = ", ".join(hosts)
        if calendar.casefold() not in {"", "personal", "hack0.dev", "hack0 community"}:
            item.organizer = calendar
        else:
            # A listing calendar may feature other hosts. Use the host named
            # on the event itself when the page has no dedicated calendar.
            if hosts:
                item.organizer = hosts[0]
            elif calendar:
                item.organizer = ""
        location = luma_location(html)
        apply_luma(item, location)
        if location["kind"] == "online":
            item.mode = "online"
            item.city = ""
            item.location = location["platform"]
        content = soup.get_text(" ", strip=True)
        if "Join Waitlist" in content or "Unirse a la lista de espera" in content:
            item.registration = "waitlist"
        elif "Registration Closed" in content or "Inscripciones cerradas" in content:
            item.registration = "closed"
    elif urlsplit(url).hostname in {"www.meetup.com", "meetup.com"}:
        if item.mode == "online":
            item.city = ""
        content = soup.get_text(" ", strip=True)
        if "Attend event" in content:
            item.registration = "open"
    return item
