"""Attach published artwork without changing event dates or verification times."""

import json
from collections import Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from events.models import Event
from events.services.extractors import extract
from events.services.http import PublicFetcher
from events.services.images import image_url, page_image
from events.services.ingestion import normalize


def find_event_image(event, html, url, shared=False):
    soup = BeautifulSoup(html, "html.parser")
    items, _ = extract(html, url)
    for item in items:
        if item.start_date == event.start_date and normalize(item.title) == normalize(event.title) and item.image_url:
            return item.image_url
    # An agenda can advertise many events but has only one site-level OG image.
    # Do not borrow it for an individual event, even when its title is mentioned.
    if shared or len({(item.title, item.start_date) for item in items}) > 1:
        return ""
    title = soup.select_one('meta[property="og:title"]')
    title = title.get("content", "") if title else soup.title.get_text() if soup.title else ""
    wanted, published = normalize(event.title), normalize(title)
    words = {word for word in wanted.split() if len(word) > 3 and not word.isdigit()}
    overlap = words.intersection(published.split())
    if wanted and (wanted in published or (len(overlap) >= 2 and len(overlap) / max(len(words), 1) >= .6)):
        return page_image(soup, url)
    return ""


class Command(BaseCommand):
    help = "Obtiene imágenes de las páginas de cada evento, respetando robots y sin alterar fechas."

    def add_arguments(self, parser):
        parser.add_argument("--cached-dir", type=Path)
        parser.add_argument("--online", action="store_true", help="Consultar las páginas oficiales que falten.")
        parser.add_argument("--limit", type=int, default=24)
        parser.add_argument("--export", type=Path)

    def handle(self, *args, **options):
        events = list(Event.objects.upcoming())
        url_counts = Counter(e.registration_url.rstrip("/") for e in events)
        cache = {}
        if options["cached_dir"]:
            root = options["cached_dir"].resolve()
            for path in root.glob("*.json"):
                try:
                    meta = json.loads(path.read_text())
                    html_path = (root / meta.get("file", "")).resolve()
                    if html_path.parent == root and html_path.is_file() and html_path.suffix == ".html":
                        for key in ["url", "final_url"]:
                            if meta.get(key):
                                cache[meta[key].rstrip("/")] = html_path
                except (OSError, ValueError, TypeError):
                    continue
        records = []
        updated = 0

        def save(event, url):
            nonlocal updated
            if url:
                Event.objects.filter(pk=event.pk, image_url="").update(image_url=url)
                event.image_url = url
                updated += 1

        for event in events:
            key = event.registration_url.rstrip("/")
            if not event.image_url and key in cache:
                try:
                    save(event, find_event_image(event, cache[key].read_text(), event.registration_url, url_counts[key] > 1))
                except (OSError, ValueError, TypeError, KeyError):
                    continue
        pending = [e for e in events if not e.image_url][:max(0, options["limit"])]

        def fetch(event):
            close_old_connections()
            try:
                url = event.registration_url
                host = urlsplit(url).hostname
                fetcher = PublicFetcher({host, "www." + host if not host.startswith("www.") else host[4:]})
                try:
                    response = fetcher.get(url)
                    return event, find_event_image(event, response.text, response.url, url_counts[url.rstrip("/")] > 1), ""
                finally:
                    fetcher.session.close()
            except Exception as error:
                return event, "", type(error).__name__
            finally:
                close_old_connections()

        if options["online"]:
            with ThreadPoolExecutor(max_workers=3) as pool:
                for event, url, error in pool.map(fetch, pending):
                    save(event, url)
                    self.stdout.write(f"{event.pk}: {'imagen publicada' if url else 'sin imagen verificable'}{(' (' + error + ')') if error else ''}")
                    self.stdout.flush()
        if options["export"]:
            for event in events:
                if image_url(event.image_url):
                    records.append({"title": event.title, "start_date": event.start_date.isoformat(), "page_url": event.registration_url, "image_url": event.image_url})
            options["export"].write_text(json.dumps({"recorded_at": timezone.now().isoformat(), "images": records}, ensure_ascii=False, indent=2) + "\n")
        self.stdout.write(f"{updated} imágenes añadidas; {sum(bool(e.image_url) for e in events)} eventos próximos con imagen.")
