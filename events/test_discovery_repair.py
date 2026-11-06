import json
from datetime import timedelta
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from events.models import (
    DiscoveredLink,
    Event,
    PageSnapshot,
    SearchEngineState,
    SearchQuery,
    Source,
)
from events.services.discovery import remember_link
from events.services.extractors import Candidate, extract
from events.services.leads import probe_links, rank_link, rejection_reason
from events.services.search import discover


def response(url, body, content_type="text/html"):
    result = requests.Response()
    result.status_code, result.url = 200, url
    result.headers["Content-Type"] = content_type
    result._content = body.encode()
    result.encoding = "utf-8"
    return result


def announcement(url, city="Puno", country="PE"):
    return response(
        url,
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Event",
                "name": "Taller de inteligencia artificial",
                "startDate": (timezone.localdate() + timedelta(days=10)).isoformat(),
                "url": url,
                "organizer": {"name": "Comunidad IA Puno"},
                "location": {
                    "@type": "Place",
                    "address": {"addressLocality": city, "addressCountry": country},
                },
            }
        )
        + "</script>",
    )


class RankingTests(SimpleTestCase):
    def test_support_and_tourism_do_not_consume_budget_even_with_search_keywords(self):
        for url in (
            "https://support.google.com/youtube/help",
            "https://en.wikipedia.org/wiki/Lima",
            "https://www.tripadvisor.com.pe/Attractions-Lima",
        ):
            self.assertEqual(
                rank_link(url, "Lima inteligencia artificial evento")[0], 0
            )
        self.assertGreater(
            rank_link(
                "https://gdg.community.dev/events/details/python-puno",
                "Taller de Python Puno",
            )[0],
            80,
        )

    def test_old_dates_lose_priority_and_missing_dates_are_not_invented(self):
        year = timezone.localdate().year
        old = rank_link(
            f"https://example.edu.pe/eventos/python-{year - 2}", f"Python {year - 2}"
        )[0]
        new = rank_link(
            f"https://example.edu.pe/eventos/python-{year}", f"Python {year}"
        )[0]
        self.assertGreater(new, old)

    def test_country_prevents_foreign_lima_from_becoming_a_peruvian_event(self):
        items, _ = extract(
            announcement("https://example.org/events/ai", "Lima", "US").text,
            "https://example.org/events/ai",
        )
        self.assertEqual(rejection_reason(items[0], items[0].url), "Fuera de Perú")

    def test_regions_and_peruvian_districts_do_not_require_a_ui_city(self):
        item = Candidate(
            "Taller de Python",
            timezone.localdate(),
            "https://example.org/evento",
            organizer="Comunidad",
            city="Puno",
        )
        self.assertEqual(rejection_reason(item, item.url), "")
        item.city, item.country = "San Luis", "PE"
        self.assertEqual(rejection_reason(item, item.url), "")


@override_settings(SEARXNG_ENGINES=["bing"], SEARXNG_INTERVAL=0)
class SearchHealthTests(TestCase):
    def setUp(self):
        self.query = SearchQuery.objects.create(
            query="IA Perú evento", family="ai_data"
        )

    @patch("events.services.discovery.seed_queries")
    @patch("events.services.search.requests.Session.get")
    def test_http_200_with_captcha_is_reported_and_persists_across_runs(
        self, get, seed
    ):
        get.return_value.json.return_value = {
            "results": [],
            "unresponsive_engines": [["bing", "CAPTCHA"]],
        }
        result = discover(2)
        self.assertEqual(result["errors"], 0)
        self.assertEqual(result["partial_queries"], 1)
        self.assertIn("bing", result["engine_errors"])
        engine = SearchEngineState.objects.get()
        self.assertGreater(
            engine.next_attempt_at, timezone.now() + timedelta(minutes=59)
        )
        SearchQuery.objects.create(query="Otra consulta Perú", family="software")
        again = discover(2)
        self.assertEqual(again["queries"], 0)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.kwargs["params"]["engines"], "bing")
        self.assertNotIn("categories", get.call_args.kwargs["params"])

    @patch("events.services.discovery.seed_queries")
    @patch("events.services.search.requests.Session.get")
    def test_unique_new_links_are_not_counted_twice(self, get, seed):
        url = "https://luma.com/python-lima"
        get.return_value.json.return_value = {
            "results": [
                {"url": url, "title": "Taller de Python Lima"},
                {"url": url + "?utm_source=test", "title": "Taller de Python Lima"},
                {"url": "https://support.google.com/help", "title": "Lima"},
            ]
        }
        result = discover(1)
        self.assertEqual(
            (
                result["links"],
                result["new_links"],
                result["duplicates"],
                result["discarded"],
            ),
            (1, 1, 1, 1),
        )
        self.assertEqual(DiscoveredLink.objects.count(), 1)

    @patch("events.services.discovery.seed_queries")
    @patch("events.services.search.requests.Session.get")
    def test_api_down_stops_early_and_does_not_poison_entire_queue(self, get, seed):
        get.side_effect = requests.ConnectionError("local service unavailable")
        result = discover(24)
        self.assertEqual(result["queries"], 1)
        self.assertEqual(result["errors"], 1)
        self.assertTrue(result["stopped"] or result["cooldowns"])


@override_settings(DISCOVERY_BROWSER_ENABLED=False, DISCOVERY_OCR_ENABLED=False)
class CandidatePipelineTests(TestCase):
    def lead(
        self,
        url="https://example.edu.pe/eventos/python-puno",
        title="Taller de Python Puno",
    ):
        return remember_link(url, title, {"url": url, "text": title}, kind="event")

    @patch("events.services.http.PublicFetcher.get")
    def test_promising_candidate_wins_over_old_irrelevant_backlog(self, get):
        self.lead("https://support.google.com/youtube/help", "Evento de IA Lima")
        lead = self.lead()
        get.return_value = announcement(lead.url)
        result = probe_links(1, pages=1)
        self.assertEqual(result["events"], 1)
        self.assertEqual(get.call_args.args[0], lead.url)
        self.assertEqual(Event.objects.get().city, "Puno")
        self.assertEqual(PageSnapshot.objects.get().lead_id, lead.pk)
        self.assertEqual(probe_links(1, pages=1)["checked"], 0)

    @patch("events.services.http.PublicFetcher.get")
    def test_missing_date_is_retained_without_publishing_or_inventing_source(self, get):
        lead = self.lead()
        get.return_value = response(
            lead.url,
            "<h1>Taller de Python</h1><p>Publicado el 10 de noviembre de 2030</p>",
        )
        result = probe_links(1, pages=1)
        self.assertEqual(result["events"], 0)
        self.assertFalse(Source.objects.exists())
        self.assertEqual(PageSnapshot.objects.get().lead, lead)
        self.assertEqual(probe_links(1, pages=1)["checked"], 0)

    @override_settings(DISCOVERY_BROWSER_ENABLED=True)
    @patch("events.services.progressive.render_page")
    @patch("events.services.http.PublicFetcher.get")
    def test_browser_fallback_is_used_for_new_candidates(self, get, render):
        lead = self.lead()
        get.return_value = response(
            lead.url, '<main id="app"></main><script src="app.js"></script>'
        )
        render.return_value = announcement(lead.url).text
        self.assertEqual(probe_links(1, pages=1)["events"], 1)
        self.assertEqual(PageSnapshot.objects.get().method, "browser")

    @override_settings(DISCOVERY_OCR_ENABLED=True)
    @patch("events.services.progressive.document_text")
    @patch("events.services.http.PublicFetcher.get")
    def test_ocr_text_is_saved_before_deciding_to_publish(self, get, document):
        lead = self.lead("https://example.edu.pe/eventos/taller-python.pdf")
        get.return_value = response(lead.url, "pdf", "application/pdf")
        document.return_value = (
            "Taller de Python\nFecha: 10 de noviembre\nOrganiza: Comunidad",
            "paddleocr_pdf",
        )
        self.assertEqual(probe_links(1, pages=1)["events"], 0)
        saved = PageSnapshot.objects.get()
        self.assertEqual(saved.method, "paddleocr_pdf")
        self.assertIn("Fecha: 10 de noviembre", saved.text)

    @patch("events.services.http.PublicFetcher.get")
    def test_robots_block_is_classified_and_not_retried_next_run(self, get):
        from events.services.http import FetchBlocked

        lead = self.lead()
        get.side_effect = FetchBlocked("robots.txt excludes this URL")
        result = probe_links(1, pages=1)
        self.assertEqual(result["error_categories"], {"robots": 1})
        lead.refresh_from_db()
        self.assertGreater(lead.next_attempt_at, timezone.now() + timedelta(days=29))
        self.assertEqual(probe_links(1, pages=1)["checked"], 0)
