import json
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import Community, SearchQuery, Source
from events.services.discovery import remember_link
from events.services.extractors import Candidate, extract
from events.services.ingestion import ingest
from events.services.leads import probe_links, rank_link
from events.services.search import query_batch
from events.test_discovery_repair import announcement, response


class DiscoveryQualityTests(TestCase):
    def test_new_announcement_preserves_verified_direct_registration(self):
        community = Community.objects.create(
            name="Comunidad Python", slug="comunidad-python"
        )
        source = Source.objects.create(
            community=community,
            name="Taller",
            url="https://example.edu.pe/eventos/python",
        )
        item = Candidate(
            "Taller de Python",
            timezone.localdate(),
            "https://tickets.example.org/python",
            organizer=community.name,
            city="Puno",
        )
        event, _ = ingest(item, source, live=True, evidence_url=source.url)
        item.url = source.url
        ingest(item, source, live=True, evidence_url=source.url)
        event.refresh_from_db()
        self.assertEqual(event.registration_url, "https://tickets.example.org/python")
        item.url = "https://tickets.example.org/nuevo-registro"
        item.field_evidence["registration_url"] = "Nueva inscripción publicada"
        ingest(item, source, live=True, evidence_url=source.url)
        event.refresh_from_db()
        self.assertEqual(event.registration_url, item.url)

    def test_international_calendars_without_peruvian_context_wait_for_review(self):
        self.assertLess(
            rank_link("https://luma.com/n8n-berlin", "n8n Meetup Berlin")[0], 30
        )
        self.assertGreater(
            rank_link("https://luma.com/n8n-lima", "n8n Meetup Lima")[0], 100
        )

    def test_small_batches_rotate_families_instead_of_starving_software(self):
        SearchQuery.objects.create(
            query="IA Perú", family="ai_data", last_attempt=timezone.now()
        )
        other = SearchQuery.objects.create(query="Software Perú", family="software")
        self.assertEqual(query_batch(1)[0], other)

    def test_explicit_venue_supplies_city_without_guessing_a_private_address(self):
        url = "https://luma.com/local-event"
        doc = {
            "@type": "Event",
            "name": "Taller Python",
            "startDate": "2030-11-10",
            "description": "Ubicación: Ubicación secreta en Chiclayo (dirección al inscribirse)",
        }
        items, _ = extract(
            '<script type="application/ld+json">' + json.dumps(doc) + "</script>", url
        )
        self.assertEqual(items[0].city, "Chiclayo")
        self.assertIn("secreta", items[0].location)
        self.assertIn("Ubicación:", items[0].field_evidence["city"])

    @override_settings(DISCOVERY_BROWSER_ENABLED=False, DISCOVERY_OCR_ENABLED=False)
    @patch("events.services.http.PublicFetcher.get")
    def test_explicit_url_still_requires_event_evidence(self, get):
        url = "https://example.org/"
        remember_link(url, "Sitio sin convocatoria", {"url": url})
        get.return_value = response(
            url, "<h1>Noticias</h1><p>Publicación: 2030-11-10</p>"
        )
        result = probe_links(1, pages=1, urls=[url])
        self.assertEqual((result["checked"], result["events"]), (1, 0))

    @override_settings(DISCOVERY_BROWSER_ENABLED=False, DISCOVERY_OCR_ENABLED=False)
    @patch("events.services.http.PublicFetcher.get")
    def test_foreign_event_does_not_expand_recommendations(self, get):
        url = "https://luma.com/python-lima-us"
        lead = remember_link(url, "Taller de Python Lima", {"url": url}, kind="event")
        foreign = announcement(url, city="Lima", country="US")
        foreign._content += b'<a href="/python-otro">Taller de Python Lima</a>'
        get.return_value = foreign
        result = probe_links(1, pages=2)
        self.assertEqual(
            (result["pages"], result["events"], result["links"]), (1, 0, 0)
        )
        lead.refresh_from_db()
        self.assertGreater(lead.next_attempt_at, timezone.now() + timedelta(days=29))

    @override_settings(DISCOVERY_BROWSER_ENABLED=False, DISCOVERY_OCR_ENABLED=False)
    @patch("events.services.http.PublicFetcher.get")
    def test_explicit_organizer_in_html_completes_structured_metadata(self, get):
        url = "https://example.edu.pe/eventos/python-puno"
        lead = remember_link(url, "Taller de Python Puno", {"url": url}, kind="event")
        content = announcement(url).text.replace(
            '"name": "Comunidad IA Puno"', '"name": ""'
        )
        get.return_value = response(
            url,
            content + "<main><p>Edición organizada por Comunidad IA Puno.</p></main>",
        )
        self.assertEqual(probe_links(1, pages=1)["events"], 1)
        lead.refresh_from_db()
        self.assertEqual(lead.source.community.name, "Comunidad IA Puno")
