import hashlib
from datetime import timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from events.models import Community, Event
from events.services.http import FetchBlocked
from events.services.modes import NOTE
from events.test_luma_location import luma_page


class FakeLuma:
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        page = self.pages[url]
        if isinstance(page, Exception):
            raise page
        return SimpleNamespace(text=page, url=url)


class VerifyModesTests(TestCase):
    def setUp(self):
        self.community = Community.objects.create(name="Comunidad", slug="comunidad")
        self.day = timezone.localdate() + timedelta(days=5)

    def make(self, title, url, mode="onsite", city="", **extra):
        key = hashlib.sha256(f"{title}|{url}".encode()).hexdigest()
        return Event.objects.create(
            community=self.community,
            title=title,
            slug=key[:20],
            fingerprint=key,
            start_date=self.day,
            registration_url=url,
            mode=mode,
            city=city,
            **extra,
        )

    def run_command(self, pages, *args):
        fetcher = FakeLuma(pages)
        out = StringIO()
        with patch(
            "events.management.commands.verify_modes.PublicFetcher",
            return_value=fetcher,
        ):
            call_command("verify_modes", *args, stdout=out)
        return out.getvalue(), fetcher

    def test_dry_run_reports_the_change_without_saving(self):
        event = self.make("Charla de IA", "https://luma.com/aaa")
        output, _ = self.run_command({"https://luma.com/aaa": luma_page("meet")})
        self.assertIn("virtual (Google Meet)", output)
        self.assertIn("1 cambian", output)
        event.refresh_from_db()
        self.assertEqual(event.mode, "onsite")

    def test_apply_marks_remote_events_and_keeps_real_in_person_ones(self):
        remote = self.make("Charla de IA", "https://luma.com/aaa")
        in_person = self.make(
            "Taller en Miraflores", "https://luma.com/bbb", city="Lima"
        )
        pages = {
            "https://luma.com/aaa": luma_page("youtube"),
            "https://luma.com/bbb": luma_page("offline", {"city": "Miraflores"}),
        }
        self.run_command(pages, "--apply")
        remote.refresh_from_db()
        in_person.refresh_from_db()
        self.assertEqual(remote.mode, "online")
        self.assertIn("verificada en Luma (YouTube)", remote.notes)
        self.assertEqual((in_person.mode, in_person.city), ("onsite", "Lima"))

    def test_in_person_event_without_city_gets_the_city_from_luma(self):
        event = self.make("Taller", "https://luma.com/ccc")
        pages = {"https://luma.com/ccc": luma_page("offline", {"city": "Arequipa"})}
        self.run_command(pages, "--apply")
        event.refresh_from_db()
        self.assertEqual((event.mode, event.city), ("onsite", "Arequipa"))

    def test_apply_is_idempotent(self):
        self.make("Charla de IA", "https://luma.com/aaa")
        pages = {"https://luma.com/aaa": luma_page("zoom")}
        self.run_command(pages, "--apply")
        output, _ = self.run_command(pages, "--apply")
        self.assertIn("0 cambian", output)

    def test_hybrid_events_and_other_platforms_are_not_touched(self):
        hybrid = self.make("Híbrido", "https://luma.com/hhh", mode="hybrid")
        meetup = self.make("Meetup", "https://www.meetup.com/g/events/1/")
        pages = {"https://luma.com/hhh": luma_page("meet")}
        _, fetcher = self.run_command(pages, "--apply")
        hybrid.refresh_from_db()
        meetup.refresh_from_db()
        self.assertEqual(hybrid.mode, "hybrid")
        self.assertEqual(meetup.mode, "onsite")
        self.assertEqual(fetcher.requested, ["https://luma.com/hhh"])

    def test_a_page_that_cannot_be_read_changes_nothing_and_is_reported(self):
        event = self.make("Charla de IA", "https://luma.com/aaa")
        pages = {"https://luma.com/aaa": FetchBlocked("bloqueado")}
        output, _ = self.run_command(pages, "--apply")
        event.refresh_from_db()
        self.assertEqual(event.mode, "onsite")
        self.assertIn("no se pudo leer", output)
        self.assertIn("1 sin respuesta", output)

    def test_unrecognised_location_types_are_listed_not_applied(self):
        event = self.make("Charla", "https://luma.com/aaa")
        output, _ = self.run_command(
            {"https://luma.com/aaa": luma_page("holograma")}, "--apply"
        )
        event.refresh_from_db()
        self.assertEqual(event.mode, "onsite")
        self.assertIn("holograma", output)

    def test_a_mode_deduced_from_hours_is_undone_when_luma_says_in_person(self):
        event = self.make("Taller", "https://luma.com/ddd", mode="online", notes=NOTE)
        pages = {"https://luma.com/ddd": luma_page("offline", {"city": "Lima"})}
        self.run_command(pages, "--apply")
        event.refresh_from_db()
        self.assertEqual(event.mode, "onsite")
        self.assertNotIn(NOTE, event.notes)
