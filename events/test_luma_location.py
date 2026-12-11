import json
from datetime import date

from django.test import SimpleTestCase

from events.services.extractors import Candidate
from events.services.modes import NOTE, apply_luma
from events.services.platforms import is_luma_url, luma_location


def luma_page(location_type, geo=None):
    """A Luma event page reduced to the __NEXT_DATA__ the project reads."""
    data = {
        "props": {
            "pageProps": {
                "initialData": {
                    "data": {
                        "event": {
                            "name": "Evento",
                            "location_type": location_type,
                            "geo_address_info": geo,
                        }
                    }
                }
            }
        }
    }
    return (
        '<html><body><script id="__NEXT_DATA__" type="application/json">'
        + json.dumps(data)
        + "</script></body></html>"
    )


class LumaLocationTests(SimpleTestCase):
    def test_virtual_platforms_are_online(self):
        for kind, name in (
            ("meet", "Google Meet"),
            ("zoom", "Zoom"),
            ("youtube", "YouTube"),
        ):
            with self.subTest(kind):
                found = luma_location(luma_page(kind))
                self.assertEqual(found["kind"], "online")
                self.assertEqual(found["platform"], name)

    def test_offline_event_reports_city_and_address(self):
        geo = {"city": "San Isidro", "address": "Av. Javier Prado 123"}
        found = luma_location(luma_page("offline", geo))
        self.assertEqual(found["kind"], "onsite")
        self.assertEqual(found["city"], "Lima")
        self.assertEqual(found["address"], "Av. Javier Prado 123")

    def test_hidden_address_still_gives_the_city(self):
        found = luma_location(
            luma_page("offline", {"mode": "obfuscated", "city": "Lima"})
        )
        self.assertEqual(
            (found["kind"], found["city"], found["address"]), ("onsite", "Lima", "")
        )

    def test_unknown_type_or_page_without_data_is_unknown(self):
        self.assertEqual(luma_location(luma_page("tba"))["kind"], "unknown")
        self.assertEqual(luma_location(luma_page(None))["kind"], "unknown")
        self.assertEqual(luma_location("<html></html>")["kind"], "unknown")

    def test_only_luma_event_links_are_recognised(self):
        for url in (
            "https://luma.com/ggm79xl1",
            "https://lu.ma/abc",
            "https://www.luma.com/x",
        ):
            self.assertTrue(is_luma_url(url), url)
        for url in (
            "https://luma.com/",
            "https://www.meetup.com/g/events/1/",
            "",
            "https://evil.example/luma.com/x",
        ):
            self.assertFalse(is_luma_url(url), url)


class ApplyLumaTests(SimpleTestCase):
    def item(self, mode="onsite", city="", location="LATAM", notes=""):
        return Candidate(
            "Taller",
            date(2026, 12, 1),
            "https://luma.com/abc",
            mode=mode,
            city=city,
            location=location,
            notes=notes,
        )

    def online(self, platform="Google Meet"):
        return {"kind": "online", "platform": platform, "city": "", "address": ""}

    def test_online_replaces_in_person_and_unknown_and_records_the_source(self):
        for mode in ("onsite", "unknown"):
            with self.subTest(mode):
                item = self.item(mode=mode, city="Lima")
                changed = apply_luma(item, self.online())
                self.assertEqual(item.mode, "online")
                self.assertIn("verificada en Luma (Google Meet)", item.notes)
                self.assertEqual(changed, {"mode", "notes"})

    def test_hybrid_and_already_online_events_are_left_alone(self):
        for mode in ("hybrid", "online"):
            with self.subTest(mode):
                item = self.item(mode=mode)
                self.assertEqual(apply_luma(item, self.online()), set())
                self.assertEqual((item.mode, item.notes), (mode, ""))

    def test_verified_note_replaces_the_deduced_one(self):
        item = self.item(mode="online", notes=NOTE)
        apply_luma(item, self.online("Zoom"))
        self.assertNotIn(NOTE, item.notes)
        self.assertIn("verificada en Luma (Zoom)", item.notes)

    def test_onsite_fills_a_missing_city_and_address_but_keeps_existing_ones(self):
        item = self.item(mode="unknown", location="")
        changed = apply_luma(
            item,
            {"kind": "onsite", "platform": "", "city": "Lima", "address": "Av. X 1"},
        )
        self.assertEqual(
            (item.mode, item.city, item.location), ("onsite", "Lima", "Av. X 1")
        )
        self.assertEqual(changed, {"mode", "city", "location"})
        kept = self.item(mode="onsite", city="Arequipa", location="Sede")
        apply_luma(
            kept, {"kind": "onsite", "platform": "", "city": "Lima", "address": "Otra"}
        )
        self.assertEqual((kept.city, kept.location), ("Arequipa", "Sede"))

    def test_in_person_page_undoes_a_mode_deduced_from_hours(self):
        item = self.item(mode="online", notes=NOTE)
        apply_luma(
            item, {"kind": "onsite", "platform": "", "city": "Lima", "address": ""}
        )
        self.assertEqual(item.mode, "onsite")
        self.assertNotIn(NOTE, item.notes)

    def test_unknown_or_failed_lookups_change_nothing(self):
        item = self.item()
        self.assertEqual(apply_luma(item, {"kind": "unknown"}), set())
        self.assertEqual(apply_luma(item, {"kind": "error", "error": "timeout"}), set())
        self.assertEqual(item.mode, "onsite")
