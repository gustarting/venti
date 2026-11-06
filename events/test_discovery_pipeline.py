import json
import threading
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import patch

import requests
from bs4 import BeautifulSoup
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from events.models import (
    Community,
    DiscoveredLink,
    Event,
    EventRevision,
    PageSnapshot,
    Reminder,
    Source,
    SourceRelationship,
)
from events.services.crawler import crawl_source, retry_delay
from events.services.discovery import (
    SearXNG,
    can_follow_event,
    canonical_url,
    links_from_html,
    record_relationship,
    remember_link,
)
from events.services.extractors import Candidate
from events.services.http import FetchBlocked
from events.services.ingestion import ingest
from events.services.progressive import (
    explicit_dates,
    html_events,
    labelled_relationships,
    render_page,
    structured_relationships,
)


class ProgressiveParsingTests(SimpleTestCase):
    @skipUnless(
        Path(settings.DISCOVERY_BROWSER_EXECUTABLE).is_file(),
        "Requires configured Chromium executable",
    )
    def test_browser_renders_javascript_through_the_controlled_fetcher(self):
        initial = requests.Response()
        initial.url, initial.status_code = "https://fixture.invalid/taller", 200
        initial.headers["Content-Type"] = "text/html; charset=utf-8"
        initial._content = b"""<main id="root"></main><script>fetch('/date.json').then(r=>r.json()).then(d=>document.getElementById('root').innerHTML='<h1>Taller de inteligencia artificial</h1><p>Fecha: '+d.date+'</p>');</script>"""
        main_thread = threading.get_ident()
        threads = []
        calls = []

        def get(target):
            calls.append(target)
            threads.append(threading.get_ident())
            response = requests.Response()
            response.url, response.status_code = target, 200
            response.headers["Content-Type"] = "application/json"
            response._content = json.dumps({"date": "21 de noviembre de 2026"}).encode()
            return response

        html = render_page(initial.url, SimpleNamespace(get=get), initial)
        self.assertEqual(
            html_events(html, initial.url)[0].start_date, date(2026, 11, 21)
        )
        self.assertEqual(calls, ["https://fixture.invalid/date.json"])
        self.assertTrue(all(thread != main_thread for thread in threads))

    def test_dates_are_not_publication_dates_or_registration_cutoffs(self):
        base = "<main><h1>Taller de machine learning</h1>{}</main>"
        for body in [
            "Publicado el 4 de noviembre de 2026",
            "Fecha de publicación: 4 de noviembre de 2026",
            "Cierre de inscripción: 4 de noviembre de 2026",
            "Fecha: 4 de noviembre",
        ]:
            self.assertEqual(
                html_events(base.format(body), "https://example.org/taller"), [], body
            )
        items = html_events(
            base.format(
                "<p>Publicado: 4 de noviembre de 2026</p><p>Fecha: 18 de noviembre de 2026</p><p>Modalidad: virtual</p>"
            ),
            "https://example.org/taller",
        )
        self.assertEqual(items[0].start_date, date(2026, 11, 18))
        self.assertIsNone(items[0].starts_at)
        self.assertIsNone(items[0].registration_deadline)
        self.assertEqual(items[0].registration, "unknown")
        self.assertEqual(items[0].mode, "online")

    def test_ranges_and_invalid_dates(self):
        self.assertEqual(
            explicit_dates("Del 11 al 13 de noviembre del 2026"),
            [date(2026, 11, 11), date(2026, 11, 13)],
        )
        self.assertEqual(explicit_dates("29 de febrero de 2026"), [])
        item = html_events(
            "<h1>Curso de ciberseguridad</h1><p>Fecha: Del 9 de noviembre al 2 de diciembre de 2026</p><p>Inversión: S/ 900</p>",
            "https://example.org/curso",
        )[0]
        self.assertEqual(
            (item.start_date, item.end_date), (date(2026, 11, 9), date(2026, 12, 2))
        )
        self.assertEqual((item.price_amount, item.price_currency), ("900", "PEN"))

    def test_conflicting_dates_remain_unpublished(self):
        self.assertEqual(
            html_events(
                "<h1>Taller AI</h1><p>Fecha: 10 de noviembre de 2026</p><p>Fecha: 18 de noviembre de 2026</p>",
                "https://example.org/taller",
            ),
            [],
        )

    def test_roles_do_not_use_speaker_employers(self):
        doc = {
            "@type": "Event",
            "name": "AI",
            "organizer": {"name": "Comunidad X"},
            "performer": {"name": "Ponente", "worksFor": {"name": "Empresa Y"}},
            "sponsor": {"name": "Aliado Z"},
        }
        soup = BeautifulSoup(
            '<script type="application/ld+json">' + json.dumps(doc) + "</script>",
            "html.parser",
        )
        relationships = list(
            structured_relationships(soup, "https://example.org/event")
        )
        self.assertEqual(
            {(r["role"], r["name"]) for r in relationships},
            {("organizer", "Comunidad X"), ("sponsor", "Aliado Z")},
        )
        soup = BeautifulSoup(
            '<h2>Ponentes</h2><div><a href="https://company.org">Empresa Y</a></div><h2>Comunidades aliadas</h2><div><a href="https://ally.org">Comunidad A</a></div>',
            "html.parser",
        )
        self.assertEqual(
            [r["role"] for r in labelled_relationships(soup, "https://example.org")],
            ["partner"],
        )

    def test_links_are_canonical_and_include_spanish_event_paths(self):
        self.assertEqual(
            canonical_url("https://lu.ma/test?utm_source=ig&x=1#about"),
            "https://luma.com/test?x=1",
        )
        self.assertEqual(canonical_url("javascript:alert(1)"), "")
        links = list(
            links_from_html(
                '<a href="/eventos/ia">Taller</a><a href="https://luma.com/abc">Inscripción</a>',
                "https://example.org",
            )
        )
        self.assertEqual(len(links), 2)

    def test_http_backoff_preserves_tls_and_gone_status(self):
        response = requests.Response()
        response.status_code = 404
        self.assertEqual(
            retry_delay(requests.HTTPError(response=response), 1)[1], timedelta(days=30)
        )
        self.assertEqual(
            retry_delay(requests.exceptions.SSLError("certificate"), 1)[1],
            timedelta(days=7),
        )
        self.assertGreaterEqual(
            retry_delay(FetchBlocked("rate", status=429, retry_after="18000"), 1)[1],
            timedelta(hours=5),
        )

    def test_searxng_json_api_contract(self):
        client = SearXNG("http://127.0.0.1:8888")
        with patch.object(client.session, "get") as get:
            get.return_value.json.return_value = {
                "results": [{"url": "https://example.org"}]
            }
            self.assertEqual(len(client.search('"Lima" "AI"')), 1)
            self.assertEqual(get.call_args.kwargs["params"]["format"], "json")
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_meetup_global_recommendations_do_not_extend_a_local_group(self):
        group = "https://www.meetup.com/es-es/aws-cloud-club-at-untels/"
        self.assertFalse(
            can_follow_event(group, "https://www.meetup.com/find/online-events/")
        )
        self.assertFalse(
            can_follow_event(group, "https://www.meetup.com/aws-ecuador/events/123/")
        )
        self.assertTrue(
            can_follow_event(
                group, "https://www.meetup.com/aws-cloud-club-at-untels/events/123/"
            )
        )
        doc = {
            "@type": "Event",
            "url": "https://www.meetup.com/aws-ecuador/events/123/",
            "organizer": {"name": "Otro grupo"},
        }
        soup = BeautifulSoup(
            '<script type="application/ld+json">' + json.dumps(doc) + "</script>",
            "html.parser",
        )
        self.assertEqual(list(structured_relationships(soup, group)), [])


class DiscoveryPersistenceTests(TestCase):
    def setUp(self):
        self.community = Community.objects.create(
            name="Comunidad de prueba", slug="prueba"
        )
        self.source = Source.objects.create(
            community=self.community,
            name="Taller de IA",
            url="https://example.org/eventos/ia",
        )

    def test_idempotent_leads_and_multiple_evidence(self):
        remember_link(
            "https://lu.ma/abc?utm_source=ig", "AI", {"url": "https://one.org"}
        )
        remember_link("https://luma.com/abc", "AI", {"url": "https://two.org"})
        remember_link("https://luma.com/abc", "AI", {"url": "https://one.org"})
        self.assertEqual(DiscoveredLink.objects.count(), 1)
        self.assertEqual(len(DiscoveredLink.objects.get().evidence), 2)

    def test_reschedule_on_detail_source_preserves_id_and_history(self):
        tomorrow = timezone.localdate() + timedelta(days=2)
        item = Candidate(
            "Taller IA",
            tomorrow,
            self.source.url,
            city="Lima",
            registration="open",
            original_text="Convocatoria original",
        )
        event, _ = ingest(item, self.source, live=True)
        item.start_date += timedelta(days=1)
        item.registration = "closed"
        updated, created = ingest(item, self.source, live=True)
        self.assertFalse(created)
        self.assertEqual(updated.pk, event.pk)
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(
            EventRevision.objects.get().changes["registration"]["before"], "open"
        )
        self.assertEqual(
            updated.evidence.get().extracted["original_text"], "Convocatoria original"
        )

    def test_shared_calendar_does_not_merge_sessions(self):
        source = Source.objects.create(
            community=self.community, name="Agenda", url="https://example.org/"
        )
        item = Candidate("Taller IA", date(2026, 11, 10), source.url)
        ingest(item, source, live=True)
        item.start_date += timedelta(days=7)
        ingest(item, source, live=True)
        self.assertEqual(Event.objects.count(), 2)

    def test_two_sources_with_different_titles_and_same_official_detail_merge(self):
        item = Candidate("Taller IA", date(2026, 11, 10), self.source.url, city="Lima")
        first, _ = ingest(item, self.source, live=True)
        second_source = Source.objects.create(
            community=self.community,
            name="Canal aliado",
            url="https://ally.example.org/agenda",
        )
        item.title = "Workshop de inteligencia artificial"
        item.url += "?utm_source=aliado"
        second, created = ingest(
            item, second_source, live=True, evidence_url=second_source.url
        )
        self.assertFalse(created)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(second.evidence.count(), 2)

    def test_reschedule_without_time_holds_reminder_until_time_is_published(self):
        at = timezone.now() + timedelta(days=5)
        item = Candidate(
            "Taller IA",
            at.date(),
            self.source.url,
            starts_at=at,
            end_date=at.date(),
            ends_at=at + timedelta(hours=2),
        )
        event, _ = ingest(item, self.source, live=True)
        user = get_user_model().objects.create_user(username="recordatorio")
        reminder = Reminder.objects.create(
            user=user, event=event, due_at=at - timedelta(hours=24)
        )
        item.start_date += timedelta(days=3)
        item.starts_at = item.ends_at = item.end_date = None
        updated, created = ingest(item, self.source, live=True)
        reminder.refresh_from_db()
        self.assertFalse(created)
        self.assertEqual(updated.pk, event.pk)
        self.assertIsNone(updated.starts_at)
        self.assertIsNone(updated.ends_at)
        self.assertIsNone(updated.end_date)
        self.assertEqual(reminder.state, "waiting_for_time")
        item.starts_at = at + timedelta(days=3)
        ingest(item, self.source, live=True)
        reminder.refresh_from_db()
        self.assertEqual(reminder.state, "pending")
        self.assertEqual(reminder.due_at, item.starts_at - timedelta(hours=24))

    def test_missing_status_does_not_reactivate_a_cancelled_event(self):
        item = Candidate(
            "Taller IA", date(2026, 11, 10), self.source.url, status="cancelled"
        )
        ingest(item, self.source, live=True)
        item.status = "announced"
        event, _ = ingest(item, self.source, live=True)
        self.assertEqual(event.status, "cancelled")
        item.field_evidence["status"] = "https://schema.org/EventScheduled"
        event, _ = ingest(item, self.source, live=True)
        self.assertEqual(event.status, "announced")

    def test_multiple_social_channels_retain_their_own_evidence(self):
        for target in [
            "https://instagram.com/comunidad",
            "https://linkedin.com/company/comunidad",
        ]:
            for _ in range(2):
                record_relationship(
                    self.source,
                    "social",
                    "Comunidad",
                    target,
                    self.source.url,
                    "Canales oficiales",
                )
        self.assertEqual(SourceRelationship.objects.count(), 2)
        self.assertEqual(DiscoveredLink.objects.count(), 2)

    @override_settings(DISCOVERY_BROWSER_ENABLED=False, DISCOVERY_OCR_ENABLED=False)
    def test_crawler_keeps_past_cancellation_and_snapshot(self):
        day = timezone.localdate() - timedelta(days=1)
        event, _ = ingest(
            Candidate("Taller AI", day, self.source.url), self.source, live=True
        )
        doc = {
            "@type": "Event",
            "name": event.title,
            "startDate": day.isoformat(),
            "eventStatus": "https://schema.org/EventCancelled",
            "organizer": {
                "name": "Organizador publicado",
                "url": "https://organizer.example.org",
            },
        }
        response = SimpleNamespace(
            url=self.source.url,
            text='<script type="application/ld+json">' + json.dumps(doc) + "</script>",
            headers={},
        )
        with patch("events.services.crawler.PublicFetcher") as fetcher:
            fetcher.return_value.get.return_value = response
            self.assertEqual(crawl_source(self.source.pk, max_pages=1)["state"], "ok")
        event.refresh_from_db()
        self.assertEqual(event.status, "cancelled")
        self.assertEqual(PageSnapshot.objects.count(), 1)
        self.assertTrue(
            SourceRelationship.objects.filter(
                event=event, role="organizer", name="Organizador publicado"
            ).exists()
        )

    def test_source_backoff_skips_network(self):
        self.source.next_attempt_at = timezone.now() + timedelta(days=1)
        self.source.save()
        with patch("events.services.crawler.PublicFetcher") as fetcher:
            self.assertEqual(crawl_source(self.source.pk)["skipped"], "retry scheduled")
            fetcher.assert_not_called()
