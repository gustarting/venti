import json
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from events.models import DiscoveredLink, Event, Evidence
from events.services import ospina
from events.services.http import FetchBlocked
from events.services.refresh import refresh_sources
from events.test_hack0 import FakeFetcher, announcement

INDEX = "https://andresospina.co/eventos-ia/datos.json"
ROOT = "https://andresospina.co/eventos-ia/evento/"
DIRECT = "https://luma.com/prueba"


class OspinaTests(TestCase):
    def setUp(self):
        self.day = timezone.localdate() + timedelta(days=20)
        self.data = {
            "v": 2,
            "cities": [["bogota", "Bogotá", "Colombia"], ["lima", "Lima", "Perú"]],
            "items": [["extranjero", "Bogotá", 0], ["oculto", "Python", 1]],
        }
        self.pages = {
            ospina.LISTING: '<ul data-visible-limit="1" data-events-endpoint="/eventos-ia/datos.json"></ul>',
            ROOT + "oculto/": announcement(ROOT + "oculto/", register=DIRECT),
            DIRECT: announcement(DIRECT, days=20),
        }
        self.client_web = FakeFetcher(self.pages)
        mock = patch(
            "events.services.ospina.PublicFetcher", return_value=self.client_web
        )
        mock.start()
        self.addCleanup(mock.stop)

    def run_scan(self, apply=True):
        self.pages[INDEX] = json.dumps(self.data)
        return ospina.scan(apply=apply)

    def test_hidden_card_uses_organizer_date_and_is_idempotent(self):
        self.data["items"].append(self.data["items"][-1])
        result = self.run_scan(False)
        self.assertEqual(result["checked"], 1)
        self.assertEqual(
            self.client_web.requested, [ospina.LISTING, INDEX, ROOT + "oculto/", DIRECT]
        )
        self.assertFalse(Event.objects.exists())
        self.assertFalse(DiscoveredLink.objects.exists())
        self.assertEqual(self.run_scan()["created"], 1)
        event = Event.objects.get()
        self.assertEqual(event.start_date, self.day)
        self.assertEqual(event.registration_url, DIRECT)
        self.pages[DIRECT] = announcement(DIRECT, days=22)
        self.assertEqual(self.run_scan()["created"], 0)
        self.assertEqual(Event.objects.get().pk, event.pk)
        self.assertEqual(Event.objects.get().start_date, self.day + timedelta(days=2))
        self.assertEqual(Evidence.objects.count(), 1)

    def test_inaccessible_undated_and_foreign_do_not_stop_next_card(self):
        for slug, page in [
            ("unavailable", FetchBlocked("robots.txt")),
            ("tba", "<h1>Taller Python</h1>Fecha por anunciar"),
            ("foreign", announcement("https://example.com/foreign", country="CO")),
        ]:
            url = "https://example.com/" + slug
            self.pages[url] = page
            self.pages[ROOT + slug + "/"] = announcement(
                ROOT + slug + "/", register=url
            )
            self.data["items"].insert(0, [slug, slug, 1])
        result = self.run_scan()
        self.assertEqual((result["created"], result["pending"]), (1, 3))
        self.assertEqual(Event.objects.get().registration_url, DIRECT)
        self.assertEqual(DiscoveredLink.objects.filter(state="review").count(), 3)

    def test_plain_text_must_confirm_the_full_date(self):
        self.pages[ROOT + "oculto/"] = announcement(
            ROOT + "oculto/", days=20, register=DIRECT
        )
        self.pages[DIRECT] = "<h1>Taller de Python</h1>2020-03-01"
        self.assertEqual(self.run_scan()["pending"], 1)
        self.pages[DIRECT] = f"<h1>Taller de Python</h1>{self.day}"
        self.assertEqual(self.run_scan()["created"], 1)
        self.assertEqual(Event.objects.get().price, "unknown")

    def test_multiple_cards_same_official_event_and_repeated_refresh(self):
        self.data["items"].append(["alias", "Otra publicación", 1])
        self.pages[ROOT + "alias/"] = announcement(
            ROOT + "alias/", register=DIRECT + "?utm_source=directorio"
        )
        self.pages[INDEX] = json.dumps(self.data)
        for expected in [1, 0]:
            result = refresh_sources(1)
            self.assertEqual(result["ospina"]["checked"], 2)
            self.assertEqual(result["created"], expected)
        self.assertEqual(Event.objects.count(), 1)

    def test_unavailable_directory_does_not_abort_other_sources(self):
        self.pages[ospina.LISTING] = FetchBlocked("Temporalmente bloqueado")
        self.assertEqual(refresh_sources(1)["errors"], 1)
