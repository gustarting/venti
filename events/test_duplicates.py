import hashlib
from datetime import datetime, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from events.models import Community, Event, Evidence, Source

LIMA = ZoneInfo("America/Lima")


class DuplicateEventsTests(TestCase):
    """Events are built directly: ingest() already merges the obvious repeats."""

    def setUp(self):
        self.community = Community.objects.create(name="Comunidad", slug="comunidad")
        self.source = Source.objects.create(
            name="Fuente", community=self.community, url="https://example.org/agenda"
        )
        self.day = timezone.localdate() + timedelta(days=5)

    def make(self, title, url, city="Lima", hour=8, **extra):
        key = hashlib.sha256(f"{title}|{url}|{city}".encode()).hexdigest()
        starts_at = (
            datetime(self.day.year, self.day.month, self.day.day, hour, tzinfo=LIMA)
            if hour is not None
            else None
        )
        return Event.objects.create(
            community=self.community,
            title=title,
            slug=key[:20],
            fingerprint=key,
            start_date=self.day,
            starts_at=starts_at,
            registration_url=url,
            city=city,
            mode="onsite",
            **extra,
        )

    def merge(self, *args):
        out = StringIO()
        call_command("merge_duplicates", *args, stdout=out)
        return out.getvalue()

    def visible(self):
        return set(
            Event.objects.filter(
                is_published=True, superseded_by__isnull=True
            ).values_list("title", flat=True)
        )

    def test_same_link_collapses_even_with_different_titles(self):
        self.make("Executive Breakfast: IA en Crédito", "https://lu.ma/abc")
        self.make(
            "Executive Breakfast: IA en Servicios Financieros",
            "https://luma.com/abc?utm_source=x",
        )
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 1)

    def test_similar_title_same_time_and_city_with_different_links(self):
        self.make("AWS Student Community Day Lima", "https://meetup.com/e/1")
        self.make("AWS Student Community Day Lima 2026", "https://luma.com/e2")
        self.make("JConf Perú 2026", "https://meetup.com/e/3", hour=13)
        self.make(
            "JConf Peru 2026 - 28 Nov - La Conferencia para desarrolladores Java",
            "https://meetup.com/e/4",
            hour=13,
        )
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 2)

    def test_most_complete_announcement_is_kept(self):
        poor = self.make("Taller de Python Lima", "https://a.example/1")
        rich = self.make(
            "Taller de Python Lima 2026",
            "https://b.example/2",
            price="free",
            description="x" * 300,
            image_url="https://b.example/p.jpg",
        )
        self.merge("--apply")
        poor.refresh_from_db()
        rich.refresh_from_db()
        self.assertEqual(poor.superseded_by_id, rich.pk)
        self.assertFalse(poor.is_published)
        self.assertTrue(rich.is_published)
        self.assertIsNone(rich.superseded_by_id)

    def test_evidence_and_redirect_are_preserved(self):
        keep = self.make(
            "Taller de Python Lima 2026", "https://b.example/2", price="free"
        )
        lose = self.make("Taller de Python Lima", "https://a.example/1")
        Evidence.objects.create(
            event=lose, source=self.source, url="https://a.example/1", live=True
        )
        self.merge("--apply")
        lose.refresh_from_db()
        self.assertEqual(lose.superseded_by_id, keep.pk)
        self.assertTrue(
            Evidence.objects.filter(event=keep, url="https://a.example/1").exists()
        )
        self.assertEqual(
            self.client.get(lose.get_absolute_url()).url, keep.get_absolute_url()
        )

    def test_one_edition_per_city_sharing_a_link_is_not_merged(self):
        for city in ("Arequipa", "Cusco", "Lima"):
            self.make(
                f"Hackathon MIPYME 2026 · {city}", "https://forms.example/h", city=city
            )
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 3)

    def test_same_title_and_link_in_two_cities_is_merged(self):
        self.make("Day of Data Trujillo 2026", "https://luma.com/dod", hour=9)
        self.make(
            "Day of Data Trujillo 2026",
            "https://luma.com/dod",
            city="Trujillo",
            hour=None,
        )
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 1)

    def test_similar_titles_in_different_cities_or_times_are_kept(self):
        self.make("Meetup de Python", "https://a.example/1", hour=8)
        self.make("Meetup de Python 2026", "https://a.example/2", city="Arequipa")
        self.make("Taller de Django", "https://a.example/3", hour=9)
        self.make("Taller de Django avanzado", "https://a.example/4", hour=15)
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 4)

    def test_event_page_registered_as_source_still_counts_as_a_shared_link(self):
        # Crawlers store each event's own page as a Source; it is not a calendar.
        Source.objects.create(
            name="Página del evento",
            community=self.community,
            url="https://luma.com/tnxh3l7j",
        )
        self.make("Executive Breakfast: IA en Crédito", "https://luma.com/tnxh3l7j")
        self.make("Executive Breakfast: IA en Servicios", "https://luma.com/tnxh3l7j")
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 1)

    def test_site_root_shared_by_two_events_is_not_the_same_event(self):
        self.make("Charla de Rust", "https://example.com/")
        self.make("Charla de Go", "https://example.com/")
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 2)

    def test_shared_calendar_url_is_not_treated_as_the_same_event(self):
        self.make("Charla de Rust", "https://example.org/agenda")
        self.make("Charla de Go", "https://example.org/agenda")
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 2)

    def test_dry_run_writes_nothing_and_apply_is_idempotent(self):
        self.make("Taller de Python Lima", "https://a.example/1")
        self.make("Taller de Python Lima 2026", "https://b.example/2")
        report = self.merge()
        self.assertIn("Taller de Python Lima", report)
        self.assertEqual(len(self.visible()), 2)
        self.merge("--apply")
        self.assertEqual(len(self.visible()), 1)
        self.assertIn("0 grupos", self.merge("--apply"))
