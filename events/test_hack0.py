import json
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from events.models import Community, Event, Source, Topic
from events.services import hack0
from events.services.extractors import Candidate
from events.services.http import FetchBlocked
from events.services.ingestion import ingest

MEETUP = "https://www.meetup.com/peru-java-user-group/events/317013493/"
LUMA = "https://luma.com/example"
LEAD = "https://hack0.dev/eventos/candidato"


def announcement(
    url,
    title="Taller de Python y Django",
    days=10,
    country="PE",
    organizer="Perú Java User Group",
    description="Evento de programación.",
    register="",
    luma_data=None,
):
    date = timezone.localdate() + timedelta(days=days)
    event = {
        "@type": "Event",
        "name": title,
        "url": url,
        "startDate": f"{date}T15:00:00Z",
        "location": {
            "@type": "Place",
            "name": "Lima",
            "address": {"addressLocality": "Lima", "addressCountry": country},
        },
        "description": description,
        "organizer": {"@type": "Organization", "name": organizer},
    }
    if register:
        event["offers"] = {"url": register}
    data = {"props": {"pageProps": {"initialData": {"data": luma_data}}}}
    return (
        f'<script type="application/ld+json">{json.dumps(event)}</script>'
        f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'
    )


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        body = self.pages[url]
        if isinstance(body, Exception):
            raise body
        return SimpleNamespace(text=body, url=url)


class ImportHack0Tests(TestCase):
    def setUp(self):
        Topic.objects.create(name="Software Engineering", slug="software-engineering")

    def run_import(self, *args, original=None, direct=MEETUP, hint="Título de hack0"):
        fetcher = FakeFetcher(
            {
                hack0.LISTING_URL: f'<a href="{LEAD}">Ver</a><a href="{LEAD}?a=b">Otra</a>',
                LEAD: announcement(LEAD, title=hint, register=direct, days=4),
                direct: announcement(direct) if original is None else original,
            }
        )
        out = StringIO()
        with patch(
            "events.management.commands.import_hack0.PublicFetcher",
            return_value=fetcher,
        ):
            call_command("import_hack0", *args, stdout=out)
        return out.getvalue(), fetcher.requested

    def test_dry_run_reports_official_title_community_and_link_without_writing(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "hack0.json"
            _, requested = self.run_import("--json", str(path))
            row = json.loads(path.read_text())["eventos"][0]
        self.assertEqual(requested, [hack0.LISTING_URL, LEAD, MEETUP])
        self.assertEqual(row["titulo"], "Taller de Python y Django")
        self.assertEqual(row["comunidad"], "Perú Java User Group")
        self.assertEqual(row["oficial"], MEETUP)
        self.assertEqual(row["temas"], ["Software Engineering"])
        self.assertFalse(Event.objects.exists())

    def test_apply_corrects_dates_titles_and_groups_without_changing_ids(self):
        community = Community.objects.create(name="Agregador", slug="agregador")
        source = Source.objects.create(
            name="Agregador", community=community, url="https://example.org/"
        )
        wrong_date = timezone.localdate() + timedelta(days=4)
        event, _ = ingest(Candidate("Título equivocado", wrong_date, MEETUP), source)
        old_slug = event.slug
        self.run_import("--apply")
        self.run_import("--apply")
        updated = Event.objects.get(pk=event.pk)
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(updated.slug, old_slug)
        self.assertEqual(updated.start_date, timezone.localdate() + timedelta(days=10))
        self.assertEqual(updated.title, "Taller de Python y Django")
        self.assertEqual(updated.community.name, "Perú Java User Group")
        self.assertEqual(updated.evidence.filter(url=MEETUP, live=True).count(), 1)
        self.assertFalse(updated.evidence.filter(url=LEAD).exists())

    def test_blocked_official_page_leaves_no_published_event(self):
        output, _ = self.run_import("--apply", original=FetchBlocked("Bloqueada"))
        self.assertIn("[pendiente]", output)
        self.assertFalse(Event.objects.exists())

    def test_rejects_unrelated_and_foreign_announcements(self):
        originals = (
            announcement(MEETUP, title="Caminata turística", description="Tour a pie"),
            announcement(MEETUP, country="CO"),
            announcement(MEETUP, days=-1),
        )
        for original in originals:
            with self.subTest(original=original):
                output, _ = self.run_import("--apply", original=original)
                self.assertIn("[descartado]", output)
        self.assertFalse(Event.objects.exists())

    def test_luma_community_and_modality_come_from_the_event_page(self):
        title = "Taller de Python y Django"
        original = announcement(
            LUMA,
            luma_data={
                "event": {"name": title, "location_type": "meet"},
                "calendar": {"name": "Python Perú"},
                "hosts": [{"name": "Anfitriona"}],
            },
        )
        self.run_import("--apply", direct=LUMA, original=original)
        event = Event.objects.get()
        self.assertEqual(event.mode, "online")
        self.assertEqual(event.city, "")
        self.assertEqual(event.location, "Google Meet")
        self.assertEqual(event.community.name, "Python Perú")
