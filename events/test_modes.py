from datetime import date

from django.test import SimpleTestCase, TestCase

from events.models import Community, Source
from events.services.extractors import Candidate
from events.services.ingestion import ingest
from events.services.modes import NOTE, mark_online, multi_country_schedule


class MultiCountryScheduleTests(SimpleTestCase):
    def test_schedule_with_several_countries_is_detected(self):
        text = "Horarios 🇲🇽 6:00 p. m. | 🇵🇪 🇨🇴 7:00 p. m. | 🇦🇷 🇨🇱 9:00 p. m."
        self.assertTrue(multi_country_schedule(text))

    def test_two_countries_sharing_one_hour_are_detected(self):
        self.assertTrue(multi_country_schedule("🇵🇪 🇨🇴 7:00 pm"))
        self.assertTrue(multi_country_schedule("🇵🇪 19:00 | 🇲🇽 18:00"))

    def test_single_country_or_flags_without_hours_are_ignored(self):
        self.assertFalse(multi_country_schedule("🇵🇪 7:00 p. m."))
        self.assertFalse(multi_country_schedule("Con invitados de 🇵🇪 🇨🇴 🇲🇽"))
        self.assertFalse(multi_country_schedule("Sábado 7:00 p. m. en Lima"))
        self.assertFalse(multi_country_schedule(""))
        self.assertFalse(multi_country_schedule(None))


class IngestModeTests(TestCase):
    def test_candidate_listing_hours_for_several_countries_is_stored_as_online(self):
        community = Community.objects.create(name="Comunidad", slug="comunidad")
        source = Source.objects.create(
            name="Fuente", community=community, url="https://example.org/agenda"
        )
        item = Candidate(
            "Taller de IA",
            date(2026, 12, 1),
            "https://example.org/e/1",
            description="Horarios 🇲🇽 6:00 p. m. | 🇵🇪 🇨🇴 7:00 p. m.",
            mode="onsite",
        )
        event, _ = ingest(item, source)
        self.assertEqual(event.mode, "online")
        self.assertIn(NOTE, event.notes)


class MarkOnlineTests(SimpleTestCase):
    def item(self, mode):
        return Candidate(
            "Taller", date(2026, 12, 1), "https://example.org/e", mode=mode
        )

    def test_onsite_and_unknown_become_online_with_an_explanatory_note(self):
        for mode in ("onsite", "unknown"):
            with self.subTest(mode):
                item = self.item(mode)
                mark_online(item)
                self.assertEqual(item.mode, "online")
                self.assertIn(NOTE, item.notes)

    def test_online_and_hybrid_are_left_alone(self):
        for mode in ("online", "hybrid"):
            with self.subTest(mode):
                item = self.item(mode)
                mark_online(item)
                self.assertEqual(item.mode, mode)
                self.assertEqual(item.notes, "")
